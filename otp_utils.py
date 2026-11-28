# otp_utils.py
import random, time

_otp_store = {}
OTP_TTL = 5 * 60  # 5 minutes

def generate_otp():
    return ''.join(str(random.randint(0, 9)) for _ in range(6))

def send_otp_console(phone):
    otp = generate_otp()
    expires = time.time() + OTP_TTL
    _otp_store[phone] = (otp, expires)
    print(f"\n[SIMULATED OTP] Sent to {phone}: {otp} (expires in {OTP_TTL//60} mins)\n")
    return otp

def verify_otp(phone, otp_entered):
    if phone not in _otp_store:
        return False
    otp_stored, expires = _otp_store[phone]
    if time.time() > expires:
        print("OTP expired.")
        return False
    if otp_stored == otp_entered:
        print("OTP verified successfully.")
        _otp_store.pop(phone)
        return True
    print("Invalid OTP entered.")
    return False
