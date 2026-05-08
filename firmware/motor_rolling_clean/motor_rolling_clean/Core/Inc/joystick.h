/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : joystick.h
  * @brief          : Header for joystick module.
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __JOYSTICK_H
#define __JOYSTICK_H

#include "stm32f4xx_hal.h"
#include <stdint.h>

#define JOY_CENTER_MIN      1500
#define JOY_CENTER_MAX      2600

#define JOY_CENTER          0
#define JOY_FORWARD         1
#define JOY_BACKWARD        2
#define JOY_LEFT            3
#define JOY_RIGHT           4
#define JOY_FORWARD_RIGHT   5
#define JOY_FORWARD_LEFT    6
#define JOY_BACKWARD_RIGHT  7
#define JOY_BACKWARD_LEFT   8

extern volatile uint32_t joystick_x;
extern volatile uint32_t joystick_y;
extern volatile uint8_t joystick_dir;
extern volatile uint8_t joystick_sw_pressed;
extern volatile GPIO_PinState joystick_sw;

void joystick_read(void);
void joystick_update_direction(void);

#endif /* __JOYSTICK_H */
