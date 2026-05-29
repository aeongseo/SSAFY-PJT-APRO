/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : dc_motor.h
  * @brief          : TT DC모터 제어 함수 선언부입니다.
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __DC_MOTOR_H
#define __DC_MOTOR_H

#include "stm32f4xx_hal.h"
#include <stdint.h>

typedef enum
{
  MOTOR_FL = 0,
  MOTOR_FR,
  MOTOR_RL,
  MOTOR_RR
} MotorId;

void motor_set(MotorId motor, int speed);
void motors_stop_all(void);

#endif /* __DC_MOTOR_H */
