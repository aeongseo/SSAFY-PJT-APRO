/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : can.h
  * @brief          : Header for CAN module.
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __CAN_H
#define __CAN_H

#include "stm32f4xx_hal.h"
#include <stdint.h>

void can_init(void);
void can_process(void);
uint8_t can_is_control_active(void);
uint8_t can_is_estop_active(void);
HAL_StatusTypeDef can_send_message(uint32_t id, const uint8_t *data, uint8_t len);

#endif /* __CAN_H */
