import struct


def decode_payload(hex_payload: str):
    payload = bytes.fromhex(hex_payload.strip())
    if len(payload) != 23:
        raise ValueError('Expected a 23-byte Kineis payload')
    t, h, p, light, sound, pot = struct.unpack('<hHHBBB', payload[:9])
    return dict(temperature=t / 100, humidity=h, pressure=p,
                light=light, sound=sound, potentiometer=pot)


if __name__ == '__main__':
    print(decode_payload('E6093C00F503806440' + '00' * 14))
