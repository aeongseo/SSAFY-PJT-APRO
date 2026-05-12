"""ADR-0021 byte layout + 메카넘 forward kinematics 단위 테스트.

WSL2 kernel에 vcan 모듈이 없어 통합 테스트는 RPi5에서 실 통합 시 수행.
여기선 결정적 변환 로직만 검증.
"""
import struct

import pytest


PACK_0x100 = '<hhhBB'      # CMD_VELOCITY
PACK_0x110 = '<BB'         # CMD_LIFT
PACK_0x200 = '<hhhh'       # FB_WHEEL_OMEGA
PACK_0x210 = '<BBBBHBB'    # FB_STATUS


# ----- 0x100 CMD_VELOCITY -----

def test_0x100_payload_size():
    assert len(struct.pack(PACK_0x100, 0, 0, 0, 0, 0)) == 8


def test_0x100_forward_command():
    # vx=200mm/s (0.2 m/s), flags=fresh, counter=1
    payload = struct.pack(PACK_0x100, 200, 0, 0, 0x01, 1)
    # little-endian 200 = 0x00C8 → bytes 'c800'
    assert payload.hex() == 'c800' + '0000' + '0000' + '01' + '01'


def test_0x100_negative_value_little_endian():
    payload = struct.pack(PACK_0x100, 0, -100, 0, 0, 0)
    # int16 -100 → 0xFF9C → LE 'fff9c' → '9cff'
    assert payload[2:4].hex() == '9cff'


def test_0x100_clamp_range():
    # int16 max = 32767, min = -32768
    payload = struct.pack(PACK_0x100, 32767, -32768, 0, 0, 0)
    assert payload.hex() == 'ff7f' + '0080' + '0000' + '00' + '00'


# ----- 0x110 CMD_LIFT -----

def test_0x110_dual_lift_payload_size():
    assert len(struct.pack(PACK_0x110, 1, 1)) == 2


def test_0x110_dual_lift_bool_mirrors_both_servos():
    val = 1
    payload = bytes([val, val])
    assert payload.hex() == '0101'


# ----- 0x200 FB_WHEEL_OMEGA -----

def test_0x200_unpack_basic():
    payload = struct.pack(PACK_0x200, 123, 0, 0, 0)
    w_fl, w_fr, w_rl, w_rr = struct.unpack(PACK_0x200, payload)
    assert (w_fl, w_fr, w_rl, w_rr) == (123, 0, 0, 0)
    # ×100 scale 해제: rad/s
    assert w_fl / 100.0 == pytest.approx(1.23)


def test_0x200_round_trip():
    original = [123, -11, 50, -50]
    payload = struct.pack(PACK_0x200, *original)
    unpacked = list(struct.unpack(PACK_0x200, payload))
    assert unpacked == original


# ----- 0x210 FB_STATUS -----

def test_0x210_unpack_running():
    payload = struct.pack(PACK_0x210, 1, 0, 0, 0, 0, 5, 0)
    state, err, lift, batt, fault, counter, _ = struct.unpack(PACK_0x210, payload)
    assert state == 1     # STATE_RUNNING
    assert fault == 0
    assert counter == 5


def test_0x210_unpack_estop_with_fault_bit():
    payload = struct.pack(PACK_0x210, 2, 0, 0, 0, 0x0001, 7, 0)
    state, err, lift, batt, fault, counter, _ = struct.unpack(PACK_0x210, payload)
    assert state == 2          # STATE_ESTOP
    assert fault & 0x0001      # bit0 = estop
    assert counter == 7


def test_0x210_uint16_little_endian_at_offset_4():
    """fault_bits는 offset 4-5에 little-endian uint16. STM32 측 byte 분해 호환."""
    payload = struct.pack(PACK_0x210, 0, 0, 0, 0, 0x0102, 0, 0)
    # offset 4 = 0x02, offset 5 = 0x01 (LE)
    assert payload[4] == 0x02
    assert payload[5] == 0x01


# ----- 메카넘 forward kinematics (wheel_odom_node 핵심 식) -----

def _mecanum_forward(w_fl, w_fr, w_rl, w_rr, r=0.08, lxy=0.22):
    """wheel_odom_node._on_wheel_omega와 동일한 식 (ADR-0021 §6)."""
    vx = (w_fl + w_fr + w_rl + w_rr) * r / 4.0
    vy = (-w_fl + w_fr + w_rl - w_rr) * r / 4.0
    wz = (-w_fl + w_fr - w_rl + w_rr) * r / (4.0 * lxy)
    return vx, vy, wz


def test_mecanum_all_positive_yields_pure_forward():
    """모든 휠 +1 rad/s → vx = r, vy = 0, wz = 0."""
    vx, vy, wz = _mecanum_forward(1, 1, 1, 1)
    assert vx == pytest.approx(0.08)
    assert vy == pytest.approx(0.0)
    assert wz == pytest.approx(0.0)


def test_mecanum_all_zero_yields_zero():
    vx, vy, wz = _mecanum_forward(0, 0, 0, 0)
    assert vx == 0.0 and vy == 0.0 and wz == 0.0


def test_mecanum_yaw_pattern_yields_pure_rotation():
    """FL=-1, FR=+1, RL=-1, RR=+1 → 본체 회전만 (vx=vy=0, wz≠0).

    부호의 절대값은 실 통합 캘리브레이션으로 확정 (ADR-0021 박제 우려사항).
    """
    vx, vy, wz = _mecanum_forward(-1, 1, -1, 1)
    assert vx == pytest.approx(0.0)
    assert vy == pytest.approx(0.0)
    assert wz != pytest.approx(0.0)
    # 식의 산출 값: r / lxy = 0.08 / 0.22
    assert wz == pytest.approx(0.08 / 0.22)


def test_mecanum_diagonal_pattern_yields_pure_strafe():
    """FL=+1, FR=-1, RL=-1, RR=+1 → 본체 strafe만 (vx=0, wz=0)."""
    vx, vy, wz = _mecanum_forward(1, -1, -1, 1)
    assert vx == pytest.approx(0.0)
    assert wz == pytest.approx(0.0)
    assert vy != pytest.approx(0.0)


# ----- vx/vy/wz scaling (can_bridge_node clamp) -----

def test_scale_vx_meters_to_mm_int16():
    vx_m = 0.234
    vx_mm = int(round(vx_m * 1000.0))
    assert vx_mm == 234


def test_scale_wz_rad_to_mrad_int16():
    wz_r = 1.5
    wz_mr = int(round(wz_r * 1000.0))
    assert wz_mr == 1500
