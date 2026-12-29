package com.lovewave.a7iiimods;

import java.nio.ByteBuffer;
import java.nio.ByteOrder;

final class UsbResponse {
    static int code(byte[] data) {
        ByteBuffer header = ByteBuffer.wrap(data).order(ByteOrder.BIG_ENDIAN);
        int command = header.getShort() & 0xffff;
        int salt = header.getShort() & 0xffff;
        return (~command - salt) & 0xffff;
    }
}
