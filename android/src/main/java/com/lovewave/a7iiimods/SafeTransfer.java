package com.lovewave.a7iiimods;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/** Host-side transaction gate. Never sends activation until every RAM chunk reads back exactly. */
final class SafeTransfer {
    static final String PREFIX="/tmp/jiritsu/../../tmp_bt/mlv2/";
    static final int CHUNK=20480;
    interface Io {
        void upload(String path, byte[] data) throws Exception;
        byte[] readFile(String path) throws Exception;
        void progress(int done,int total);
    }
    static void stageAndActivate(Io io, byte[] tar) throws Exception {
        if(tar==null||tar.length==0) throw new IOException("Empty pack");
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        int count=(tar.length+CHUNK-1)/CHUNK;
        if(count>1000)throw new IOException("Too many chunks");
        for(int n=0;n<count;n++){
            byte[] chunk=Arrays.copyOfRange(tar,n*CHUNK,Math.min(tar.length,(n+1)*CHUNK));
            String path=PREFIX+String.format(Locale.US,"p%03d",n);
            io.upload(path,chunk);
            byte[] read=io.readFile(path);
            if(!MessageDigest.isEqual(chunk,read)) throw new IOException("Camera readback mismatch at chunk "+n);
            digest.update(read);
            io.progress(n+1,count);
        }
        if(!MessageDigest.isEqual(digest.digest(),MessageDigest.getInstance("SHA-256").digest(tar)))
            throw new IOException("Camera pack digest mismatch");
        // A timeout during this last command is ambiguous: never retry activation automatically.
        io.upload(PREFIX+"usb_ready",new byte[]{'o','k',10});
    }
    static boolean receiptOk(byte[] receipt){
        if(receipt==null||receipt.length>1048576)return false;
        String text=new String(receipt,StandardCharsets.UTF_8);
        String pre=null,post=null;int state=0;
        for(String raw:text.split("\\r?\\n")){
            String line=raw.trim();
            if(line.startsWith("A7M3_RAM_REFUSED")||line.startsWith("A7M3_RAM_GUARD_REFUSED")||line.startsWith("A7M3_RAM_VERIFY_FAILED")||line.equals("A7M3_RAM_PERSISTENT_CHANGED")||line.equals("A7M3_RAM_LOCKED"))return false;
            if(line.startsWith("A7M3_RAM_PRE ")){if(pre!=null)return false;pre=line.substring(13);}
            if(line.equals("A7M3_RAM_INSTALLED")){if(state!=0||pre==null)return false;state=1;}
            if(line.startsWith("A7M3_RAM_POST ")){if(state!=1||post!=null)return false;post=line.substring(14);}
            if(line.equals("A7M3_RAM_PERSISTENT_UNCHANGED")){if(state!=1||post==null||!post.equals(pre))return false;state=2;}
            if(line.equals("A7M3_RAM_USB_DONE")){if(state!=2)return false;state=3;}
        }
        return state==3&&pre!=null&&pre.matches("preload=(absent|[0-9a-f]{64}) setting_manifest=[0-9a-f]{64}");
    }
}
