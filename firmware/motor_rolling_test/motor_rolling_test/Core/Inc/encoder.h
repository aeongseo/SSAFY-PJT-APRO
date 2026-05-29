/* USER CODE BEGIN Header */
/**
  ******************************************************************************
  * @file           : encoder.h
  * @brief          : Header for encoder module.
  ******************************************************************************
  */
/* USER CODE END Header */

#ifndef __ENCODER_H
#define __ENCODER_H

#include "stm32f4xx_hal.h"
#include <stdint.h>

typedef enum
{
  ENCODER_FL = 0,
  ENCODER_FR,
  ENCODER_RL,
  ENCODER_RR
} EncoderId;

/* Raw timer counter values are kept as 32-bit values because TIM5 is 32-bit. */
extern volatile uint32_t encoder_fl_count;
extern volatile uint32_t encoder_fr_count;
extern volatile uint32_t encoder_rl_count;
extern volatile uint32_t encoder_rr_count;

extern volatile int32_t encoder_fl_accum;
extern volatile int32_t encoder_fr_accum;
extern volatile int32_t encoder_rl_accum;
extern volatile int32_t encoder_rr_accum;

extern volatile float fl_dist_m;
extern volatile float fr_dist_m;
extern volatile float rl_dist_m;
extern volatile float rr_dist_m;

extern volatile float fl_omega_rad_s;
extern volatile float fr_omega_rad_s;
extern volatile float rl_omega_rad_s;
extern volatile float rr_omega_rad_s;

void encoder_init(void);
void encoder_poll(void);
void encoder_reset(void);

uint32_t encoder_get_count(EncoderId id);
float encoder_get_distance(EncoderId id);
float encoder_get_omega_rad_s(EncoderId id);

#endif /* __ENCODER_H */
