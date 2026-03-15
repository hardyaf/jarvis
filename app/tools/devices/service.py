def perform_device_action(device_name: str, action_name: str, action_payload: dict | None = None):
    # Stub for proof-of-concept fake device control.
    return {
        "device_name": device_name,
        "action_name": action_name,
        "action_payload": action_payload or {},
        "result": "stub_success",
    }
