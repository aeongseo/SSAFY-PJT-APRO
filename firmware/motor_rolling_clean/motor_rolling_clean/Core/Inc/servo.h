/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : servo.h
  * @brief          : 서보모터 제어 함수 선언부입니다.
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __SERVO_H
#define __SERVO_H

#include "stm32f4xx_hal.h"
#include <stdint.h>

void servo_set_us(uint8_t servo_id, uint16_t pulse_us);
void servo_set_angle(uint8_t servo_id, uint8_t angle);
void servo_set_lift_target(uint8_t servo_id, uint8_t lift_high);
void servo_process(void);

#endif /* __SERVO_H */
