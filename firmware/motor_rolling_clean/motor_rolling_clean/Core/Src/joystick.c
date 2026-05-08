#include "joystick.h"

/* hadc1은 main.c에서 CubeMX가 만든 조이스틱 ADC용 핸들입니다. */
extern ADC_HandleTypeDef hadc1;

/* 아래 변수들은 디버거에서 확인하거나 main.c/mecanum.c에서 쓰기 위해 joystick.h에 extern으로 공개합니다. */
volatile uint32_t joystick_x = 0;
volatile uint32_t joystick_y = 0;
volatile uint8_t joystick_dir = JOY_CENTER;
volatile uint8_t joystick_sw_pressed = 0;
volatile GPIO_PinState joystick_sw = GPIO_PIN_SET;

/**
  * @brief 조이스틱의 X/Y ADC 값을 방향 값으로 변환합니다.
  * @retval None
  */
void joystick_update_direction(void)
{
  /* X축과 Y축을 먼저 따로 판정한 뒤, 두 축을 합쳐 최종 방향을 정합니다. */
  uint8_t x_state = JOY_CENTER;
  uint8_t y_state = JOY_CENTER;

  if (joystick_y > JOY_CENTER_MAX)
  {
    /* 현재 배선에서는 Y값이 크면 뒤쪽으로 민 것으로 판단합니다. */
    y_state = JOY_BACKWARD;
  }
  else if (joystick_y < JOY_CENTER_MIN)
  {
    /* 현재 배선에서는 Y값이 작으면 앞쪽으로 민 것으로 판단합니다. */
    y_state = JOY_FORWARD;
  }

  if (joystick_x > JOY_CENTER_MAX)
  {
    /* 현재 배선에서는 X값이 크면 오른쪽으로 민 것으로 판단합니다. */
    x_state = JOY_RIGHT;
  }
  else if (joystick_x < JOY_CENTER_MIN)
  {
    /* 현재 배선에서는 X값이 작으면 왼쪽으로 민 것으로 판단합니다. */
    x_state = JOY_LEFT;
  }

  if (x_state == JOY_CENTER && y_state == JOY_CENTER)
  {
    joystick_dir = JOY_CENTER;
  }
  else if (x_state == JOY_CENTER && y_state == JOY_FORWARD)
  {
    joystick_dir = JOY_FORWARD;
  }
  else if (x_state == JOY_CENTER && y_state == JOY_BACKWARD)
  {
    joystick_dir = JOY_BACKWARD;
  }
  else if (x_state == JOY_LEFT && y_state == JOY_CENTER)
  {
    joystick_dir = JOY_LEFT;
  }
  else if (x_state == JOY_RIGHT && y_state == JOY_CENTER)
  {
    joystick_dir = JOY_RIGHT;
  }
  else if (x_state == JOY_RIGHT && y_state == JOY_FORWARD)
  {
    joystick_dir = JOY_FORWARD_RIGHT;
  }
  else if (x_state == JOY_LEFT && y_state == JOY_FORWARD)
  {
    joystick_dir = JOY_FORWARD_LEFT;
  }
  else if (x_state == JOY_RIGHT && y_state == JOY_BACKWARD)
  {
    joystick_dir = JOY_BACKWARD_RIGHT;
  }
  else if (x_state == JOY_LEFT && y_state == JOY_BACKWARD)
  {
    joystick_dir = JOY_BACKWARD_LEFT;
  }
}

/**
  * @brief 조이스틱 ADC 2개와 스위치 입력 1개를 읽습니다.
  * @retval None
  */
void joystick_read(void)
{
  /* ADC 변환을 시작합니다. 현재 설정은 rank 1=X축, rank 2=Y축입니다. */
  HAL_ADC_Start(&hadc1);

  if (HAL_ADC_PollForConversion(&hadc1, 10) == HAL_OK)
  {
    /* 첫 번째 변환 결과를 X축 값으로 저장합니다. */
    joystick_x = HAL_ADC_GetValue(&hadc1);
  }

  if (HAL_ADC_PollForConversion(&hadc1, 10) == HAL_OK)
  {
    /* 두 번째 변환 결과를 Y축 값으로 저장합니다. */
    joystick_y = HAL_ADC_GetValue(&hadc1);
  }

  /* 이 프로젝트는 DMA/연속변환이 아니라 폴링 방식이라 읽은 뒤 ADC를 멈춥니다. */
  HAL_ADC_Stop(&hadc1);

  /* 조이스틱 스위치는 풀업 입력이므로 눌리면 GPIO_PIN_RESET이 됩니다. */
  joystick_sw = HAL_GPIO_ReadPin(GPIOB, GPIO_PIN_1);

  if (joystick_sw == GPIO_PIN_RESET)
  {
    joystick_sw_pressed = 1;
  }
  else
  {
    joystick_sw_pressed = 0;
  }
}
