#ifndef LIFT_H
#define LIFT_H

#include <stdint.h>

/* 1 degree per 5ms tick gives about 450ms for 0 to 90 degrees. */
#define LIFT_RAMP_STEP_DEG  1U
#define LIFT_NUM_SERVOS     2U
#define LIFT_TARGET_MAX_DEG 90U

void lift_init(void);
void lift_set_target(uint8_t servo_idx, uint8_t target_deg);
void lift_process(void);

#endif /* LIFT_H */
