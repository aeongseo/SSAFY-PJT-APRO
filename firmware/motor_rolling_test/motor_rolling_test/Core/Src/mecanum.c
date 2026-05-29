#include "mecanum.h"
#include "dc_motor.h"

/* 조이스틱 테스트용 기본 PWM 속도입니다. */
#define MECANUM_SPEED 500
#define MECANUM_PWM_MAX 999
/* L/2 + W/2 = 0.22m 입니다. 회전 속도 wz가 각 바퀴 선속도에 더해지는 계수입니다. */
#define MECANUM_ROTATION_K_M 0.22f
/* 160RPM, 바퀴 반지름 0.08m 기준 이론 최대 바퀴 선속도입니다. PWM 스케일 변환에 씁니다. */
#define MECANUM_MAX_WHEEL_SPEED_M_S 1.34f

static int mecanum_clamp_pwm(float wheel_m_s)
{
  /* m/s 단위 바퀴 목표 속도를 motor_set()이 받는 -999~999 PWM 값으로 바꿉니다. */
  int pwm = (int)((wheel_m_s * (float)MECANUM_PWM_MAX) / MECANUM_MAX_WHEEL_SPEED_M_S);

  if (pwm > MECANUM_PWM_MAX)
  {
    pwm = MECANUM_PWM_MAX;
  }
  else if (pwm < -MECANUM_PWM_MAX)
  {
    pwm = -MECANUM_PWM_MAX;
  }

  return pwm;
}

/**
  * @brief 메카넘휠 4개를 모두 정지시킵니다.
  * @retval None
  */
void mecanum_stop(void)
{
  motors_stop_all();
}

void mecanum_cmd_velocity(int16_t vx_mm_s, int16_t vy_mm_s, int16_t wz_mrad_s)
{
  /* CAN payload 단위(mm/s, mrad/s)를 물리 단위(m/s, rad/s)로 변환합니다. */
  float vx = (float)vx_mm_s / 1000.0f;
  float vy = (float)vy_mm_s / 1000.0f;
  float wz = (float)wz_mrad_s / 1000.0f;

  /*
   * 메카넘 역기구학입니다.
   * vx: 전후 이동, vy: 좌우 이동, wz: 제자리 회전 명령을 4개 바퀴 선속도로 변환합니다.
   */
  float fl_m_s = vx - vy - (MECANUM_ROTATION_K_M * wz);
  float fr_m_s = vx + vy + (MECANUM_ROTATION_K_M * wz);
  float rl_m_s = vx + vy - (MECANUM_ROTATION_K_M * wz);
  float rr_m_s = vx - vy + (MECANUM_ROTATION_K_M * wz);

  motor_set(MOTOR_FL, mecanum_clamp_pwm(fl_m_s));
  motor_set(MOTOR_FR, mecanum_clamp_pwm(fr_m_s));
  motor_set(MOTOR_RL, mecanum_clamp_pwm(rl_m_s));
  motor_set(MOTOR_RR, mecanum_clamp_pwm(rr_m_s));
}

/**
  * @brief 로봇을 제자리에서 시계방향으로 회전시킵니다.
  * @retval None
  */
void mecanum_rotate_clockwise(void)
{
  /* 왼쪽 바퀴는 전진, 오른쪽 바퀴는 후진시키면 제자리 시계방향 회전이 됩니다. */
  motor_set(MOTOR_FL, MECANUM_SPEED);
  motor_set(MOTOR_FR, -MECANUM_SPEED);
  motor_set(MOTOR_RL, MECANUM_SPEED);
  motor_set(MOTOR_RR, -MECANUM_SPEED);
}

/**
  * @brief 로봇을 제자리에서 반시계방향으로 회전시킵니다.
  * @retval None
  */
void mecanum_rotate_counterclockwise(void)
{
  /* 시계방향 회전과 반대로, 왼쪽 바퀴는 후진하고 오른쪽 바퀴는 전진합니다. */
  motor_set(MOTOR_FL, -MECANUM_SPEED);
  motor_set(MOTOR_FR, MECANUM_SPEED);
  motor_set(MOTOR_RL, -MECANUM_SPEED);
  motor_set(MOTOR_RR, MECANUM_SPEED);
}
