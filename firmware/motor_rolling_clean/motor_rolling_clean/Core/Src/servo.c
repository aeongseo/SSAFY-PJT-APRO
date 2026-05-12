#include "servo.h"

/* 서보 PWM 기준값입니다. 이 프로젝트에서는 1000us를 0도, 1950us를 90도로 확정합니다. */
#define SERVO_MIN_PULSE_US   1000
#define SERVO_MAX_PULSE_US   1950
#define SERVO_MAX_ANGLE_DEG  90
#define SERVO_LIFT_RAMP_STEP_US 10
#define SERVO_COUNT 2

static uint16_t lift_current_us[SERVO_COUNT] = {
  SERVO_MIN_PULSE_US,
  SERVO_MIN_PULSE_US,
};

static uint16_t lift_target_us[SERVO_COUNT] = {
  SERVO_MIN_PULSE_US,
  SERVO_MIN_PULSE_US,
};

/* htim12는 main.c에서 CubeMX가 만든 서보 PWM용 타이머 핸들입니다. */
extern TIM_HandleTypeDef htim12;

/**
  * @brief 서보모터에 PWM 펄스 폭을 마이크로초(us) 단위로 직접 넣습니다.
  * @param servo_id 1이면 TIM12 CH1 서보, 2이면 TIM12 CH2 서보입니다.
  * @param pulse_us 서보에 넣을 펄스 폭입니다. 1000us는 0도, 1950us는 90도입니다.
  * @retval None
  */
void servo_set_us(uint8_t servo_id, uint16_t pulse_us)
{
  /* 1000us보다 작은 값은 0도 기준값으로 제한합니다. */
  if (pulse_us < SERVO_MIN_PULSE_US)
  {
    pulse_us = SERVO_MIN_PULSE_US;
  }

  /* 1950us보다 큰 값은 90도 기준값으로 제한합니다. */
  if (pulse_us > SERVO_MAX_PULSE_US)
  {
    pulse_us = SERVO_MAX_PULSE_US;
  }

  if (servo_id == 1)
  {
    /* 1번 서보는 TIM12 채널 1번 핀으로 PWM을 출력합니다. */
    __HAL_TIM_SET_COMPARE(&htim12, TIM_CHANNEL_1, pulse_us);
  }
  else if (servo_id == 2)
  {
    /* 2번 서보는 TIM12 채널 2번 핀으로 PWM을 출력합니다. */
    __HAL_TIM_SET_COMPARE(&htim12, TIM_CHANNEL_2, pulse_us);
  }
}

/**
  * @brief 서보모터를 각도 기준으로 움직입니다.
  * @param servo_id 1이면 TIM12 CH1 서보, 2이면 TIM12 CH2 서보입니다.
  * @param angle 목표 각도입니다. 0~90도 범위로 사용합니다.
  * @retval None
  */
void servo_set_angle(uint8_t servo_id, uint8_t angle)
{
  /* 90도보다 큰 값은 90도로 제한합니다. */
  if (angle > SERVO_MAX_ANGLE_DEG)
  {
    angle = SERVO_MAX_ANGLE_DEG;
  }

  /* 0~90도를 1000~1950us로 선형 변환합니다. */
  uint16_t pulse_us = SERVO_MIN_PULSE_US
      + (((uint32_t)angle * (SERVO_MAX_PULSE_US - SERVO_MIN_PULSE_US)) / SERVO_MAX_ANGLE_DEG);

  /* 계산된 펄스 폭을 실제 PWM 출력 함수로 보냅니다. */
  servo_set_us(servo_id, pulse_us);
}

void servo_set_lift_target(uint8_t servo_id, uint8_t lift_high)
{
  if (servo_id < 1U || servo_id > SERVO_COUNT)
  {
    return;
  }

  lift_target_us[servo_id - 1U] =
      lift_high ? SERVO_MAX_PULSE_US : SERVO_MIN_PULSE_US;
}

void servo_process(void)
{
  for (uint8_t i = 0U; i < SERVO_COUNT; i++)
  {
    if (lift_current_us[i] < lift_target_us[i])
    {
      uint16_t next_us = lift_current_us[i] + SERVO_LIFT_RAMP_STEP_US;
      lift_current_us[i] = (next_us > lift_target_us[i]) ?
          lift_target_us[i] : next_us;
    }
    else if (lift_current_us[i] > lift_target_us[i])
    {
      uint16_t next_us = lift_current_us[i] - SERVO_LIFT_RAMP_STEP_US;
      lift_current_us[i] = (next_us < lift_target_us[i]) ?
          lift_target_us[i] : next_us;
    }

    servo_set_us((uint8_t)(i + 1U), lift_current_us[i]);
  }
}
