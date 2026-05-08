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
HAL_StatusTypeDef can_send_message(uint32_t id, uint8_t *data, uint8_t len);

#endif /* __CAN_H */
