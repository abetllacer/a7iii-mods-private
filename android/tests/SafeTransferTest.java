package com.lovewave.a7iiimods;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.*;

public final class SafeTransferTest {
    
    static final class Fake implements SafeTransfer.Io {
        Map<String,byte[]> files=new HashMap<>();
        int failAt,corruptAt,ops,activationAttempts;
        boolean activated;
        Fake(int failAt,int corruptAt){this.failAt=failAt;this.corruptAt=corruptAt;}
        void tick()throws IOException{if(++ops==failAt)throw new IOException("simulated USB interruption");}
        public void upload(String p,byte[] data)throws IOException{
            if(p.endsWith("usb_ready"))activationAttempts++;
            tick();files.put(p,data.clone());if(p.endsWith("usb_ready"))activated=true;
        }
        public byte[] readFile(String p)throws IOException{
            tick();byte[] b=files.get(p).clone();
            if(ops==corruptAt)b[0]^=1;
            return b;
        }
        public void progress(int done,int total){}
    }
    static void require(boolean b,String msg){if(!b)throw new AssertionError(msg);}
    public static void main(String[] args)throws Exception{
        for(int size:new int[]{286720,296960,358400,389120,501760}) testPack(size);
    }
    static void testPack(int size)throws Exception{
        byte[] PACK=new byte[size];
        int N=(PACK.length+SafeTransfer.CHUNK-1)/SafeTransfer.CHUNK;
        new Random(42).nextBytes(PACK);
        Fake normal=new Fake(-1,-1);SafeTransfer.stageAndActivate(normal,PACK);
        require(normal.activated&&normal.activationAttempts==1,"normal activation");
        for(int fail=1;fail<=2*N;fail++){
            Fake f=new Fake(fail,-1);
            try{SafeTransfer.stageAndActivate(f,PACK);throw new AssertionError("interruption not rejected");}
            catch(IOException expected){}
            require(f.activationAttempts==0&&!f.activated,"activation attempted after interrupted staging "+fail);
        }
        for(int i=2;i<=2*N;i+=2){
            Fake f=new Fake(-1,i);
            try{SafeTransfer.stageAndActivate(f,PACK);throw new AssertionError("corruption not rejected");}
            catch(IOException expected){}
            require(f.activationAttempts==0&&!f.activated,"activation attempted after corruption "+i);
        }
        Fake finalFail=new Fake(2*N+1,-1);
        try{SafeTransfer.stageAndActivate(finalFail,PACK);throw new AssertionError("activation timeout not propagated");}
        catch(IOException expected){}
        require(finalFail.activationAttempts==1,"activation must not retry");
        String manifest="preload=absent setting_manifest="+"a".repeat(64);
        String receipt="A7M3_RAM_LAUNCH_START pid=854 kit=/tmp_bt/kit\nA7M3_RAM_PRE "+manifest+"\nA7M3_RAM_INSTALLED\nA7M3_RAM_POST "+manifest+"\nA7M3_RAM_PERSISTENT_UNCHANGED\nA7M3_RAM_USB_DONE\n";
        require(!SafeTransfer.receiptOk(("A7M3_RAM_LAUNCH_START pid=854 kit=/tmp_bt/kit\nA7M3_RAM_PRE "+manifest+"\n").getBytes(StandardCharsets.UTF_8)),"early receipt accepted");
        require(!SafeTransfer.receiptOk(receipt.replace("A7M3_RAM_POST "+manifest,"A7M3_RAM_POST "+manifest.replace("a".repeat(64),"b".repeat(64))).getBytes(StandardCharsets.UTF_8)),"changed persistent state accepted");
        require(!SafeTransfer.receiptOk((receipt+"A7M3_RAM_PERSISTENT_CHANGED\n").getBytes(StandardCharsets.UTF_8)),"explicit persistent change accepted");
        require(!SafeTransfer.receiptOk(receipt.replace("A7M3_RAM_INSTALLED\n","").getBytes(StandardCharsets.UTF_8)),"missing install marker accepted");
        require(!SafeTransfer.receiptOk(receipt.replace("A7M3_RAM_USB_DONE\n","").getBytes(StandardCharsets.UTF_8)),"missing done marker accepted");
        require(SafeTransfer.receiptOk(receipt.getBytes(StandardCharsets.UTF_8)),"valid receipt");
        require(!SafeTransfer.receiptOk("A7M3_RAM_USB_DONE".getBytes(StandardCharsets.UTF_8)),"incomplete receipt accepted");
        require(!SafeTransfer.receiptOk(receipt.replace("A7M3_RAM_INSTALLED","NOT_A7M3_RAM_INSTALLED").getBytes(StandardCharsets.UTF_8)),"false receipt accepted");
        require(!SafeTransfer.receiptOk(null),"null receipt accepted");
        System.out.println("PASS: "+(2*N)+" staging interruption cases, "+N+" corruption cases, activation timeout and receipt checks.");
    }
}
