#include "lift.h"
#include "servo.h"

typedef struct
{
  uint8_t current_deg;
  uint8_t target_deg;
} LiftServoState;

static LiftServoState s_lift[LIFT_NUM_SERVOS];

void lift_init(void)
{
  for (uint8_t i = 0U; i < LIFT_NUM_SERVOS; i++)
  {
    s_lift[i].current_deg = 0U;
    s_lift[i].target_deg = 0U;
    servo_set_angle((uint8_t)(i + 1U), 0U);
  }
}

void lift_set_target(uint8_t servo_idx, uint8_t target_deg)
{
  if (servo_idx < 1U || servo_idx > LIFT_NUM_SERVOS)
  {
    return;
  }

  if (target_deg > LIFT_TARGET_MAX_DEG)
  {
    target_deg = LIFT_TARGET_MAX_DEG;
  }

  s_lift[servo_idx - 1U].target_deg = target_deg;
}

void lift_process(void)
{
  for (uint8_t i = 0U; i < LIFT_NUM_SERVOS; i++)
  {
    uint8_t cur = s_lift[i].current_deg;
    uint8_t tgt = s_lift[i].target_deg;

    if (cur == tgt)
    {
      continue;
    }

    if (cur < tgt)
    {
      uint16_t next = (uint16_t)cur + LIFT_RAMP_STEP_DEG;
      cur = (next > tgt) ? tgt : (uint8_t)next;
    }
    else
    {
      cur = (cur < LIFT_RAMP_STEP_DEG ||
          (uint8_t)(cur - LIFT_RAMP_STEP_DEG) < tgt) ?
          tgt : (uint8_t)(cur - LIFT_RAMP_STEP_DEG);
    }

    s_lift[i].current_deg = cur;
    servo_set_angle((uint8_t)(i + 1U), cur);
  }
}
