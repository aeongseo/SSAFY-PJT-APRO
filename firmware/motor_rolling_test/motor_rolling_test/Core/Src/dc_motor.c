#include "dc_motor.h"

/* htim2는 앞쪽 두 TT모터의 PWM을 만드는 타이머입니다. */
extern TIM_HandleTypeDef htim2;

/* htim4는 뒤쪽 두 TT모터의 PWM을 만드는 타이머입니다. */
extern TIM_HandleTypeDef htim4;

/**
  * @brief TT모터 1개의 방향과 속도를 설정합니다.
  * @param motor 제어할 바퀴입니다. FL/FR/RL/RR 중 하나를 넣습니다.
  * @param speed -999~999 범위의 속도입니다. 양수는 정방향, 음수는 역방향, 0은 정지입니다.
  * @retval None
  */
void motor_set(MotorId motor, int speed)
{
  /* TIM2/TIM4의 Period가 999라서 PWM duty도 최대 999로 제한합니다. */
  if (speed > 999)
  {
    speed = 999;
  }

  /* 음수 방향도 PWM duty 계산을 위해 -999보다 작아지지 않게 제한합니다. */
  if (speed < -999)
  {
    speed = -999;
  }

  /* dir1/dir2는 모터 드라이버의 방향 입력 핀 상태입니다. */
  GPIO_PinState dir1 = GPIO_PIN_RESET;
  GPIO_PinState dir2 = GPIO_PIN_RESET;

  /* duty는 타이머 compare 레지스터에 넣을 PWM 크기입니다. */
  uint16_t duty = 0;

  if (speed > 0)
  {
    /* 양수 속도는 IN1=HIGH, IN2=LOW 조합으로 정방향 회전을 만듭니다. */
    dir1 = GPIO_PIN_SET;
    dir2 = GPIO_PIN_RESET;
    duty = (uint16_t)speed;
  }
  else if (speed < 0)
  {
    /* 음수 속도는 IN1=LOW, IN2=HIGH 조합으로 역방향 회전을 만듭니다. */
    dir1 = GPIO_PIN_RESET;
    dir2 = GPIO_PIN_SET;
    duty = (uint16_t)(-speed);
  }

  switch (motor)
  {
    case MOTOR_FL:
      /* 앞왼쪽 바퀴는 방향 PC4/PC5, PWM TIM2 CH1을 사용합니다. */
      HAL_GPIO_WritePin(GPIOC, GPIO_PIN_4, dir1);
      HAL_GPIO_WritePin(GPIOC, GPIO_PIN_5, dir2);
      __HAL_TIM_SET_COMPARE(&htim2, TIM_CHANNEL_1, duty);
      break;

    case MOTOR_FR:
      /* 앞오른쪽 바퀴는 방향 PB12/PB13, PWM TIM2 CH3을 사용합니다. */
      HAL_GPIO_WritePin(GPIOB, GPIO_PIN_12, dir1);
      HAL_GPIO_WritePin(GPIOB, GPIO_PIN_13, dir2);
      __HAL_TIM_SET_COMPARE(&htim2, TIM_CHANNEL_3, duty);
      break;

    case MOTOR_RL:
      /* 뒤왼쪽 바퀴는 방향 PA10/PA11, PWM TIM4 CH1을 사용합니다. */
      HAL_GPIO_WritePin(GPIOA, GPIO_PIN_10, dir1);
      HAL_GPIO_WritePin(GPIOA, GPIO_PIN_11, dir2);
      __HAL_TIM_SET_COMPARE(&htim4, TIM_CHANNEL_1, duty);
      break;

    case MOTOR_RR:
      /* 뒤오른쪽 바퀴는 방향 PC2/PC3, PWM TIM4 CH2를 사용합니다. */
      HAL_GPIO_WritePin(GPIOC, GPIO_PIN_2, dir1);
      HAL_GPIO_WritePin(GPIOC, GPIO_PIN_3, dir2);
      __HAL_TIM_SET_COMPARE(&htim4, TIM_CHANNEL_2, duty);
      break;
  }
}

/**
  * @brief 네 개의 TT모터를 모두 정지시킵니다.
  * @retval None
  */
void motors_stop_all(void)
{
  /* motor_set(..., 0)은 방향핀을 LOW/LOW로 만들고 PWM duty를 0으로 만듭니다. */
  motor_set(MOTOR_FL, 0);
  motor_set(MOTOR_FR, 0);
  motor_set(MOTOR_RL, 0);
  motor_set(MOTOR_RR, 0);
}
