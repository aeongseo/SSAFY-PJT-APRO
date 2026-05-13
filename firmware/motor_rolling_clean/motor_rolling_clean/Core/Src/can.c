#include "can.h"
#include "main.h"
#include "encoder.h"
#include "lift.h"
#include "mecanum.h"

extern CAN_HandleTypeDef hcan1;

/* APRO CAN 프로토콜에서 확정한 표준 ID입니다. 낮은 ID일수록 CAN 버스 우선순위가 높습니다. */
#define CAN_ID_CMD_VELOCITY     0x100U
#define CAN_ID_CMD_LIFT         0x110U
#define CAN_ID_CMD_EMERGENCY    0x120U
#define CAN_ID_FB_WHEEL_OMEGA   0x200U
#define CAN_ID_FB_STATUS        0x210U

/* 50Hz는 20ms 주기입니다. 명령이 200ms 동안 안 오면 안전을 위해 정지합니다. */
#define CAN_CMD_TIMEOUT_MS      200U
#define CAN_FB_WHEEL_PERIOD_MS  20U
#define CAN_FB_STATUS_PERIOD_MS 1000U

/* CAN 상태 변수입니다. IRQ callback과 main loop 양쪽에서 보므로 일부는 volatile로 둡니다. */
static volatile uint8_t can_started = 0;
static volatile uint8_t can_estop = 0;
static uint8_t can_status_counter = 0;
static uint32_t last_cmd_tick_ms = 0;
static uint32_t last_wheel_fb_tick_ms = 0;
static uint32_t last_status_fb_tick_ms = 0;

static int16_t can_get_i16_le(const uint8_t *data)
{
  /* CAN payload는 little-endian으로 약속했습니다. data[0]이 하위 바이트입니다. */
  return (int16_t)((uint16_t)data[0] | ((uint16_t)data[1] << 8));
}

static void can_put_i16_le(uint8_t *data, uint8_t offset, int16_t value)
{
  /* int16 값을 RPi가 읽기 쉬운 little-endian 2바이트로 쪼갭니다. */
  data[offset] = (uint8_t)((uint16_t)value & 0xFFU);
  data[offset + 1U] = (uint8_t)(((uint16_t)value >> 8) & 0xFFU);
}

static int16_t can_scale_omega(float omega_rad_s)
{
  /* 프로토콜 규격: rad/s 값을 100배 해서 int16으로 보냅니다. 예: 1.23rad/s -> 123 */
  int32_t scaled = (int32_t)(omega_rad_s * 100.0f);

  if (scaled > 32767)
  {
    scaled = 32767;
  }
  else if (scaled < -32768)
  {
    scaled = -32768;
  }

  return (int16_t)scaled;
}

void can_init(void)
{
  CAN_FilterTypeDef filter = {0};

  /*
   * 지금은 PoC라 모든 표준 ID를 FIFO0로 받습니다.
   * 나중에 트래픽이 많아지면 0x100/0x110/0x120만 통과하도록 마스크를 좁히면 됩니다.
   */
  filter.FilterBank = 0;
  filter.FilterMode = CAN_FILTERMODE_IDMASK;
  filter.FilterScale = CAN_FILTERSCALE_32BIT;
  filter.FilterIdHigh = 0x0000;
  filter.FilterIdLow = 0x0000;
  filter.FilterMaskIdHigh = 0x0000;
  filter.FilterMaskIdLow = 0x0000;
  filter.FilterFIFOAssignment = CAN_RX_FIFO0;
  filter.FilterActivation = ENABLE;
  filter.SlaveStartFilterBank = 14;

  if (HAL_CAN_ConfigFilter(&hcan1, &filter) != HAL_OK)
  {
    Error_Handler();
  }

  if (HAL_CAN_Start(&hcan1) != HAL_OK)
  {
    Error_Handler();
  }

  if (HAL_CAN_ActivateNotification(&hcan1, CAN_IT_RX_FIFO0_MSG_PENDING) != HAL_OK)
  {
    Error_Handler();
  }

  can_started = 1U;
}

HAL_StatusTypeDef can_send_message(uint32_t id, const uint8_t *data, uint8_t len)
{
  CAN_TxHeaderTypeDef tx_header = {0};
  uint32_t tx_mailbox;

  /* CAN classic frame payload는 최대 8바이트입니다. */
  if (!can_started || len > 8U)
  {
    return HAL_ERROR;
  }

  tx_header.StdId = id;
  tx_header.IDE = CAN_ID_STD;
  tx_header.RTR = CAN_RTR_DATA;
  tx_header.DLC = len;
  tx_header.TransmitGlobalTime = DISABLE;

  return HAL_CAN_AddTxMessage(&hcan1, &tx_header, (uint8_t *)data, &tx_mailbox);
}

static void can_send_wheel_omega(void)
{
  uint8_t data[8];

  /* 0x200: FL, FR, RL, RR 순서로 각 바퀴 각속도(rad/s * 100)를 보냅니다. */
  can_put_i16_le(data, 0U, can_scale_omega(encoder_get_omega_rad_s(ENCODER_FL)));
  can_put_i16_le(data, 2U, can_scale_omega(encoder_get_omega_rad_s(ENCODER_FR)));
  can_put_i16_le(data, 4U, can_scale_omega(encoder_get_omega_rad_s(ENCODER_RL)));
  can_put_i16_le(data, 6U, can_scale_omega(encoder_get_omega_rad_s(ENCODER_RR)));

  (void)can_send_message(CAN_ID_FB_WHEEL_OMEGA, data, 8U);
}

static void can_send_status(void)
{
  uint8_t data[8] = {0};

  /* 0x210: state/err/lift/batt/fault/counter/reserved 형식입니다. 아직 미사용 값은 0으로 둡니다. */
  data[0] = can_estop ? 2U : 1U;
  data[1] = 0U;
  data[2] = 0U;
  data[3] = 0U;
  data[4] = can_estop ? 1U : 0U;
  data[5] = 0U;
  data[6] = can_status_counter++;
  data[7] = 0U;

  (void)can_send_message(CAN_ID_FB_STATUS, data, 8U);
}

void can_process(void)
{
  uint32_t now = HAL_GetTick();

  /* 마지막 속도 명령이 200ms 넘게 끊기면 통신 끊김으로 보고 정지합니다. */
  if (can_started && !can_estop && last_cmd_tick_ms != 0U &&
      (now - last_cmd_tick_ms) > CAN_CMD_TIMEOUT_MS)
  {
    last_cmd_tick_ms = 0U;
    mecanum_stop();
  }

  if ((now - last_wheel_fb_tick_ms) >= CAN_FB_WHEEL_PERIOD_MS)
  {
    last_wheel_fb_tick_ms = now;
    can_send_wheel_omega();
  }

  if ((now - last_status_fb_tick_ms) >= CAN_FB_STATUS_PERIOD_MS)
  {
    last_status_fb_tick_ms = now;
    can_send_status();
  }
}

uint8_t can_is_control_active(void)
{
  uint32_t now = HAL_GetTick();
  /* CAN 명령이 아직 유효한지 확인합니다. 필요하면 다른 모듈에서 안전 판단에 쓸 수 있습니다. */
  return (uint8_t)(can_estop || (last_cmd_tick_ms != 0U &&
      (now - last_cmd_tick_ms) <= CAN_CMD_TIMEOUT_MS));
}

uint8_t can_is_estop_active(void)
{
  return can_estop;
}

void HAL_CAN_RxFifo0MsgPendingCallback(CAN_HandleTypeDef *hcan)
{
  CAN_RxHeaderTypeDef rx_header;
  uint8_t data[8];

  if (hcan->Instance != CAN1)
  {
    return;
  }

  if (HAL_CAN_GetRxMessage(hcan, CAN_RX_FIFO0, &rx_header, data) != HAL_OK)
  {
    return;
  }

  if (rx_header.IDE != CAN_ID_STD)
  {
    return;
  }

  switch (rx_header.StdId)
  {
    case CAN_ID_CMD_VELOCITY:
      if (rx_header.DLC == 8U && !can_estop)
      {
        /* 0x100: RPi가 보낸 vx, vy, wz를 읽고 즉시 메카넘 역기구학으로 반영합니다. */
        int16_t vx_mm_s = can_get_i16_le(&data[0]);
        int16_t vy_mm_s = can_get_i16_le(&data[2]);
        int16_t wz_mrad_s = can_get_i16_le(&data[4]);
        last_cmd_tick_ms = HAL_GetTick();
        mecanum_cmd_velocity(vx_mm_s, vy_mm_s, wz_mrad_s);
      }
      break;

    case CAN_ID_CMD_LIFT:
    {
      if (rx_header.DLC < 1U)
      {
        break;
      }

      uint8_t s1 = data[0] ? LIFT_TARGET_MAX_DEG : 0U;
      uint8_t s2 = (rx_header.DLC >= 2U) ?
          (data[1] ? LIFT_TARGET_MAX_DEG : 0U) : s1;

      lift_set_target(1U, s1);
      lift_set_target(2U, s2);
      break;
    }

    case CAN_ID_CMD_EMERGENCY:
      if (rx_header.DLC >= 1U)
      {
        /* 0x120: SW e-stop입니다. 1이면 즉시 모터 정지, 0이면 e-stop 해제입니다. */
        can_estop = data[0] ? 1U : 0U;
        if (can_estop)
        {
          last_cmd_tick_ms = 0U;
          mecanum_stop();
        }
      }
      break;

    default:
      break;
  }
}
