#include "encoder.h"

/* 아래 타이머 핸들은 main.c에서 CubeMX가 만든 엔코더 타이머입니다. */
extern TIM_HandleTypeDef htim1;  // 뒤왼쪽 엔코더 타이머입니다.
extern TIM_HandleTypeDef htim3;  // 앞오른쪽 엔코더 타이머입니다.
extern TIM_HandleTypeDef htim5;  // 앞왼쪽 엔코더 타이머입니다. STM32F4에서 TIM5는 32비트입니다.
extern TIM_HandleTypeDef htim8;  // 뒤오른쪽 엔코더 타이머입니다.

/* 디버거에서 바로 확인할 수 있도록 현재 하드웨어 카운터 값을 전역 변수로 보관합니다. */
volatile uint32_t encoder_fl_count = 0;
volatile uint32_t encoder_fr_count = 0;
volatile uint32_t encoder_rl_count = 0;
volatile uint32_t encoder_rr_count = 0;

volatile int32_t encoder_fl_accum = 0;
volatile int32_t encoder_fr_accum = 0;
volatile int32_t encoder_rl_accum = 0;
volatile int32_t encoder_rr_accum = 0;

volatile float fl_dist_m = 0.0f;
volatile float fr_dist_m = 0.0f;
volatile float rl_dist_m = 0.0f;
volatile float rr_dist_m = 0.0f;

/* 각 바퀴의 현재 각속도(rad/s)입니다. 0x200 피드백을 만들 때 사용합니다. */
volatile float fl_omega_rad_s = 0.0f;
volatile float fr_omega_rad_s = 0.0f;
volatile float rl_omega_rad_s = 0.0f;
volatile float rr_omega_rad_s = 0.0f;

/* 이전 카운터 값은 encoder_poll() 내부 계산에만 필요하므로 이 파일 안에서만 보이게 static으로 둡니다. */
static uint32_t fl_prev = 0;
static uint32_t fr_prev = 0;
static uint32_t rl_prev = 0;
static uint32_t rr_prev = 0;
static uint32_t prev_tick_ms = 0;

#define FL_ENCODER_SIGN (-1)
#define FR_ENCODER_SIGN (-1)
#define RL_ENCODER_SIGN (-1)
#define RR_ENCODER_SIGN (-1)

#define WHEEL_DIAMETER_M      0.08f
#define ENCODER_COUNT_PER_REV 1987.0f
#define METER_PER_COUNT       ((WHEEL_DIAMETER_M * 3.1415926f) / ENCODER_COUNT_PER_REV)
/* 엔코더 count 1개가 바퀴 몇 rad 회전에 해당하는지입니다. */
#define RAD_PER_COUNT         ((2.0f * 3.1415926f) / ENCODER_COUNT_PER_REV)

/**
  * @brief 누적 엔코더 카운트를 바퀴 이동 거리(m)로 변환합니다.
  * @param count 누적 엔코더 카운트입니다.
  * @retval 바퀴가 굴러간 거리(m)입니다.
  */
static float encoder_calc_distance(int32_t count)
{
  return count * METER_PER_COUNT;
}

/**
  * @brief 16비트 타이머의 현재값과 이전값 차이를 overflow까지 고려해서 계산합니다.
  * @param now 현재 타이머 카운터 값입니다.
  * @param prev 이전 타이머 카운터 값입니다.
  * @retval 이번 주기 동안 변한 엔코더 카운트입니다.
  */
static int32_t encoder_delta_16(uint32_t now, uint32_t prev)
{
  /* uint16_t로 자른 뒤 int16_t로 해석하면 16비트 타이머 overflow가 자연스럽게 처리됩니다. */
  return (int32_t)((int16_t)((uint16_t)(now - prev)));
}

/**
  * @brief 32비트 타이머의 현재값과 이전값 차이를 계산합니다.
  * @param now 현재 타이머 카운터 값입니다.
  * @param prev 이전 타이머 카운터 값입니다.
  * @retval 이번 주기 동안 변한 엔코더 카운트입니다.
  */
static int32_t encoder_delta_32(uint32_t now, uint32_t prev)
{
  /* 한 번의 polling 주기에서 2^31 카운트 이상 변하지만 않으면 overflow도 처리됩니다. */
  return (int32_t)(now - prev);
}

/**
  * @brief 엔코더 타이머를 시작하고 카운터 기준값을 초기화합니다.
  * @retval None
  */
void encoder_init(void)
{
  __HAL_TIM_SET_COUNTER(&htim5, 0);
  __HAL_TIM_SET_COUNTER(&htim3, 0);
  __HAL_TIM_SET_COUNTER(&htim1, 0);
  __HAL_TIM_SET_COUNTER(&htim8, 0);

  HAL_TIM_Encoder_Start(&htim5, TIM_CHANNEL_ALL);
  HAL_TIM_Encoder_Start(&htim3, TIM_CHANNEL_ALL);
  HAL_TIM_Encoder_Start(&htim1, TIM_CHANNEL_ALL);
  HAL_TIM_Encoder_Start(&htim8, TIM_CHANNEL_ALL);

  __HAL_TIM_SET_COUNTER(&htim5, 0);
  __HAL_TIM_SET_COUNTER(&htim3, 0);
  __HAL_TIM_SET_COUNTER(&htim1, 0);
  __HAL_TIM_SET_COUNTER(&htim8, 0);

  fl_prev = __HAL_TIM_GET_COUNTER(&htim5);
  fr_prev = __HAL_TIM_GET_COUNTER(&htim3);
  rl_prev = __HAL_TIM_GET_COUNTER(&htim1);
  rr_prev = __HAL_TIM_GET_COUNTER(&htim8);
  prev_tick_ms = HAL_GetTick();
}

/**
  * @brief 엔코더 누적 카운트와 거리 값을 모두 0으로 초기화합니다.
  * @retval None
  */
void encoder_reset(void)
{
  encoder_fl_count = 0;
  encoder_fr_count = 0;
  encoder_rl_count = 0;
  encoder_rr_count = 0;

  encoder_fl_accum = 0;
  encoder_fr_accum = 0;
  encoder_rl_accum = 0;
  encoder_rr_accum = 0;

  fl_dist_m = 0.0f;
  fr_dist_m = 0.0f;
  rl_dist_m = 0.0f;
  rr_dist_m = 0.0f;

  fl_omega_rad_s = 0.0f;
  fr_omega_rad_s = 0.0f;
  rl_omega_rad_s = 0.0f;
  rr_omega_rad_s = 0.0f;

  encoder_init();
}

/**
  * @brief 현재 엔코더 값을 읽고 바퀴별 누적 카운트와 거리 값을 갱신합니다.
  * @retval None
  */
void encoder_poll(void)
{
  /* 이전 poll 이후 지난 시간(dt)을 계산해서 count 변화량을 rad/s로 바꿉니다. */
  uint32_t now_tick_ms = HAL_GetTick();
  uint32_t dt_ms = now_tick_ms - prev_tick_ms;
  uint32_t fl_now = __HAL_TIM_GET_COUNTER(&htim5);  // TIM5는 32비트라 전체 값을 그대로 읽습니다.
  uint32_t fr_now = __HAL_TIM_GET_COUNTER(&htim3);  // TIM3는 16비트지만 자료형 통일을 위해 uint32_t에 담습니다.
  uint32_t rl_now = __HAL_TIM_GET_COUNTER(&htim1);  // TIM1은 16비트지만 자료형 통일을 위해 uint32_t에 담습니다.
  uint32_t rr_now = __HAL_TIM_GET_COUNTER(&htim8);  // TIM8은 16비트지만 자료형 통일을 위해 uint32_t에 담습니다.

  encoder_fl_count = fl_now;
  encoder_fr_count = fr_now;
  encoder_rl_count = rl_now;
  encoder_rr_count = rr_now;

  int32_t fl_delta = encoder_delta_32(fl_now, fl_prev);
  int32_t fr_delta = encoder_delta_16(fr_now, fr_prev);
  int32_t rl_delta = encoder_delta_16(rl_now, rl_prev);
  int32_t rr_delta = encoder_delta_16(rr_now, rr_prev);

  fl_prev = fl_now;
  fr_prev = fr_now;
  rl_prev = rl_now;
  rr_prev = rr_now;

  encoder_fl_accum += (int32_t)(FL_ENCODER_SIGN * fl_delta);
  encoder_fr_accum += (int32_t)(FR_ENCODER_SIGN * fr_delta);
  encoder_rl_accum += (int32_t)(RL_ENCODER_SIGN * rl_delta);
  encoder_rr_accum += (int32_t)(RR_ENCODER_SIGN * rr_delta);

  fl_dist_m = encoder_calc_distance(encoder_fl_accum);
  fr_dist_m = encoder_calc_distance(encoder_fr_accum);
  rl_dist_m = encoder_calc_distance(encoder_rl_accum);
  rr_dist_m = encoder_calc_distance(encoder_rr_accum);

  if (dt_ms > 0U)
  {
    /* omega = delta_count * rad_per_count / dt 입니다. dt_ms라서 1000/dt_ms를 곱합니다. */
    float inv_dt_s = 1000.0f / (float)dt_ms;
    fl_omega_rad_s = (float)(FL_ENCODER_SIGN * fl_delta) * RAD_PER_COUNT * inv_dt_s;
    fr_omega_rad_s = (float)(FR_ENCODER_SIGN * fr_delta) * RAD_PER_COUNT * inv_dt_s;
    rl_omega_rad_s = (float)(RL_ENCODER_SIGN * rl_delta) * RAD_PER_COUNT * inv_dt_s;
    rr_omega_rad_s = (float)(RR_ENCODER_SIGN * rr_delta) * RAD_PER_COUNT * inv_dt_s;
  }

  prev_tick_ms = now_tick_ms;
}

/**
  * @brief 선택한 바퀴의 현재 하드웨어 카운터 값을 반환합니다.
  * @param id 확인할 엔코더 위치입니다.
  * @retval 현재 하드웨어 카운터 값입니다.
  */
uint32_t encoder_get_count(EncoderId id)
{
  switch (id)
  {
    case ENCODER_FL: return encoder_fl_count;
    case ENCODER_FR: return encoder_fr_count;
    case ENCODER_RL: return encoder_rl_count;
    case ENCODER_RR: return encoder_rr_count;
    default: return 0;
  }
}

/**
  * @brief 선택한 바퀴의 누적 이동 거리(m)를 반환합니다.
  * @param id 확인할 엔코더 위치입니다.
  * @retval 누적 이동 거리(m)입니다.
  */
float encoder_get_distance(EncoderId id)
{
  switch (id)
  {
    case ENCODER_FL: return fl_dist_m;
    case ENCODER_FR: return fr_dist_m;
    case ENCODER_RL: return rl_dist_m;
    case ENCODER_RR: return rr_dist_m;
    default: return 0.0f;
  }
}

float encoder_get_omega_rad_s(EncoderId id)
{
  switch (id)
  {
    case ENCODER_FL: return fl_omega_rad_s;
    case ENCODER_FR: return fr_omega_rad_s;
    case ENCODER_RL: return rl_omega_rad_s;
    case ENCODER_RR: return rr_omega_rad_s;
    default: return 0.0f;
  }
}
