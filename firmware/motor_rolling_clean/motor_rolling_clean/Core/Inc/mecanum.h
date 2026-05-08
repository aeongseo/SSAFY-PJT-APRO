/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : mecanum.h
  * @brief          : Header for mecanum drive module.
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __MECANUM_H
#define __MECANUM_H

#include <stdint.h>

void mecanum_set_direction(uint8_t direction);
void mecanum_rotate_clockwise(void);
void mecanum_rotate_counterclockwise(void);
void mecanum_stop(void);

#endif /* __MECANUM_H */
