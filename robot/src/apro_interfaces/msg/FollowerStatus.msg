std_msgs/Header header
string order_id
uint32 current_index
float64 cross_track_error
uint8 state
string message

# State enum
uint8 STATE_IDLE                = 0
uint8 STATE_FOLLOWING            = 1
uint8 STATE_ARRIVED              = 2
uint8 STATE_STOPPED_DEVIATION    = 3
uint8 STATE_UNSUPPORTED_ACTION   = 4    # ROTATE 등 미구현 액션 수신 시