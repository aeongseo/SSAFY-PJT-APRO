#include "mecanum.h"
#include "joystick.h"
#include "dc_motor.h"

/* 조이스틱 테스트용 기본 PWM 속도입니다. */
#define MECANUM_SPEED 500

/**
  * @brief 정수의 절댓값을 구합니다.
  * @param value 절댓값을 구할 정수입니다.
  * @retval value의 절댓값입니다.
  */
static int mecanum_abs(int value)
{
  return (value < 0) ? -value : value;
}

/**
  * @brief 네 바퀴 속도 중 가장 큰 절댓값을 구합니다.
  * @param fl 앞왼쪽 바퀴 속도입니다.
  * @param fr 앞오른쪽 바퀴 속도입니다.
  * @param rl 뒤왼쪽 바퀴 속도입니다.
  * @param rr 뒤오른쪽 바퀴 속도입니다.
  * @retval 네 값 중 가장 큰 절댓값입니다.
  */
static int mecanum_max_abs(int fl, int fr, int rl, int rr)
{
  int max = mecanum_abs(fl);

  if (mecanum_abs(fr) > max)
  {
    max = mecanum_abs(fr);
  }

  if (mecanum_abs(rl) > max)
  {
    max = mecanum_abs(rl);
  }

  if (mecanum_abs(rr) > max)
  {
    max = mecanum_abs(rr);
  }

  return max;
}

/**
  * @brief 전진/좌우 이동 성분을 메카넘휠 4개의 바퀴 속도로 변환합니다.
  * @param forward 전진 성분입니다. 양수는 전진, 음수는 후진입니다.
  * @param strafe_right 좌우 성분입니다. 양수는 오른쪽, 음수는 왼쪽입니다.
  * @retval None
  */
static void mecanum_drive(int forward, int strafe_right)
{
  /*
   * 메카넘 기본 조합입니다.
   * 전진은 네 바퀴에 같은 부호로 들어가고,
   * 좌우 이동은 대각선 바퀴쌍이 같은 부호가 되도록 더해집니다.
   */
  int fl = forward + strafe_right;
  int fr = forward - strafe_right;
  int rl = forward - strafe_right;
  int rr = forward + strafe_right;

  /* 대각선 이동처럼 합산 결과가 1000이 되면 다시 MECANUM_SPEED 범위로 줄입니다. */
  int max = mecanum_max_abs(fl, fr, rl, rr);

  if (max > MECANUM_SPEED)
  {
    fl = (fl * MECANUM_SPEED) / max;
    fr = (fr * MECANUM_SPEED) / max;
    rl = (rl * MECANUM_SPEED) / max;
    rr = (rr * MECANUM_SPEED) / max;
  }

  motor_set(MOTOR_FL, fl);
  motor_set(MOTOR_FR, fr);
  motor_set(MOTOR_RL, rl);
  motor_set(MOTOR_RR, rr);
}

/**
  * @brief 메카넘휠 4개를 모두 정지시킵니다.
  * @retval None
  */
void mecanum_stop(void)
{
  motors_stop_all();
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

/**
  * @brief 조이스틱 방향값을 메카넘휠 4개 속도 조합으로 바꿉니다.
  * @param direction JOY_FORWARD, JOY_LEFT 같은 조이스틱 방향 값입니다.
  * @retval None
  */
void mecanum_set_direction(uint8_t direction)
{
  switch (direction)
  {
    case JOY_FORWARD:
      /* 전진: 네 바퀴가 모두 같은 방향으로 돕니다. */
      mecanum_drive(MECANUM_SPEED, 0);
      break;

    case JOY_BACKWARD:
      /* 후진: 전진과 반대 방향으로 네 바퀴가 돕니다. */
      mecanum_drive(-MECANUM_SPEED, 0);
      break;

    case JOY_LEFT:
      /* 왼쪽 이동: strafe_right에 음수를 넣습니다. */
      mecanum_drive(0, -MECANUM_SPEED);
      break;

    case JOY_RIGHT:
      /* 오른쪽 이동: strafe_right에 양수를 넣습니다. */
      mecanum_drive(0, MECANUM_SPEED);
      break;

    case JOY_FORWARD_RIGHT:
      /* 전진+오른쪽: FL/RR 대각선 바퀴쌍만 정방향으로 돕니다. */
      mecanum_drive(MECANUM_SPEED, MECANUM_SPEED);
      break;

    case JOY_FORWARD_LEFT:
      /* 전진+왼쪽: FR/RL 대각선 바퀴쌍만 정방향으로 돕니다. */
      mecanum_drive(MECANUM_SPEED, -MECANUM_SPEED);
      break;

    case JOY_BACKWARD_RIGHT:
      /* 후진+오른쪽: FR/RL 대각선 바퀴쌍만 역방향으로 돕니다. */
      mecanum_drive(-MECANUM_SPEED, MECANUM_SPEED);
      break;

    case JOY_BACKWARD_LEFT:
      /* 후진+왼쪽: FL/RR 대각선 바퀴쌍만 역방향으로 돕니다. */
      mecanum_drive(-MECANUM_SPEED, -MECANUM_SPEED);
      break;

    default:
      /* 조이스틱 중앙이거나 알 수 없는 값이면 모든 바퀴를 정지합니다. */
      mecanum_stop();
      break;
  }
}
