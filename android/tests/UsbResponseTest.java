package com.lovewave.a7iiimods;

import java.nio.ByteBuffer;

public class UsbResponseTest {
    public static void main(String[] args) {
        ByteBuffer header = ByteBuffer.allocate(4);
        for (int expected : new int[]{2, 4, 6, 8, 9}) {
            for (int salt = 0; salt <= 65535; salt++) {
                header.putShort(0, (short)(65535 - ((expected + salt) % 65536)));
                header.putShort(2, (short)salt);
                if (UsbResponse.code(header.array()) != expected)
                    throw new AssertionError("code " + expected + ", salt " + salt);
            }
        }
        System.out.println("PASS 327680 response headers");
    }
}
