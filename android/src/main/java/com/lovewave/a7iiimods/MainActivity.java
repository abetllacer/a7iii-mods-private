package com.lovewave.a7iiimods;

import android.app.*;
import android.content.*;
import android.content.res.AssetManager;
import android.hardware.usb.*;
import android.os.*;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.RippleDrawable;
import android.graphics.drawable.StateListDrawable;
import android.content.res.ColorStateList;
import android.view.*;
import android.widget.*;
import java.io.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import org.json.*;

public final class MainActivity extends Activity {
    static final int VID=0x054c, MASS=0x0c02, SERVICE=0x0336, TIMEOUT=5000;
    static final String PERMISSION="com.lovewave.a7iiimods.USB_PERMISSION";
    UsbManager manager;
    TextView status, log, details, percent, gate, cameraLine;
    static final int BG=0xff10111b, PANEL=0xff1b1d2b, BORDER=0xff35384a, GOLD=0xffe8c98e, INK=0xfff7f4ef, MUTED=0xffabb1c4, GREEN=0xff89d6ad, AMBER=0xffffcc82;
    Button scan, diagnostic, install, copy;
    CheckBox coldReset;
    PowerManager.WakeLock wake;
    boolean diagnosticPassed=false;
    static final String RECOVERY="recovery_required";
    CheckBox confirm;
    ProgressBar progress;
    volatile boolean busy=false;
    volatile String denied="";
    final StringBuilder history=new StringBuilder();
    boolean receiverRegistered=false;
    final BroadcastReceiver receiver=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){
            if(PERMISSION.equals(i.getAction())){
                UsbDevice d=i.getParcelableExtra(UsbManager.EXTRA_DEVICE);
                if(d!=null && !i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED,false)) denied=d.getDeviceName();
            } else if(!busy) refresh();
        }
    };
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        manager=(UsbManager)getSystemService(USB_SERVICE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        ScrollView viewport=new ScrollView(this);viewport.setFillViewport(true);viewport.setBackgroundColor(BG);
        viewport.setClipToPadding(false);
        if(Build.VERSION.SDK_INT>=30) viewport.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(i.left,i.top,i.right,i.bottom);return insets;
        });
        LinearLayout root=column();root.setPadding(dp(20),dp(20),dp(20),dp(24));viewport.addView(root,new ScrollView.LayoutParams(-1,-2));

        LinearLayout hero=row();hero.setGravity(Gravity.CENTER_VERTICAL);
        ImageView icon=new ImageView(this);icon.setImageResource(R.drawable.ic_launcher);icon.setContentDescription("A7 III MODS icon");
        hero.addView(icon,new LinearLayout.LayoutParams(dp(72),dp(72)));
        LinearLayout words=column();LinearLayout.LayoutParams wp=new LinearLayout.LayoutParams(0,-2,1);wp.leftMargin=dp(14);hero.addView(words,wp);
        words.addView(kicker("LOVEWAVE / CAMERA TOOLS"));
        words.addView(heading("A7 III MODS",27));
        words.addView(label("RAM installer  •  v0.4.0 Safety Alpha",12,MUTED));
        add(root,hero,20);

        LinearLayout camera=panel();
        camera.addView(kicker("01  /  CAMERA CONNECTION"));
        cameraLine=heading("Checking USB…",19);camera.addView(cameraLine);
        camera.addView(label("Sony ILCE-7M3  •  FW 4.04 only",13,MUTED));
        scan=button("Check camera / pack",false);add(camera,scan,0);add(root,camera,12);
        LinearLayout pack=panel();pack.addView(kicker("02  /  BUILT-IN MOD PACK"));
        details=label("Verifying pack…",14,INK);details.setLineSpacing(dp(3),1);pack.addView(details);add(root,pack,18);

        root.addView(heading("Safety checklist",20));
        add(root,label("Required before each operation. Verify on the camera itself.",13,MUTED),10);
        LinearLayout checks=panel();
        confirm=check("I verified ILCE-7M3 firmware 4.04, Bluetooth OFF, Mass Storage USB, and sufficient camera battery.");
        coldReset=check("I removed the camera battery for 10–15 seconds, reinserted it and disconnected all SD cards before this operation.");
        add(checks,confirm,12);
        View line=new View(this);line.setBackgroundColor(BORDER);checks.addView(line,new LinearLayout.LayoutParams(-1,dp(1)));
        add(checks,coldReset,0);add(root,checks,12);
        LinearLayout actions=panel();
        actions.addView(kicker("03  /  DIAGNOSTIC & INSTALL"));
        gate=label("",13,AMBER);gate.setLineSpacing(dp(2),1);add(actions,gate,10);
        diagnostic=button("Test service mode",false);add(actions,diagnostic,2);
        add(actions,label("No mod files uploaded during this test.",12,MUTED),8);
        install=button("Load MODS into RAM",true);add(actions,install,0);add(root,actions,14);

        LinearLayout transfer=panel();
        LinearLayout progressHeader=row();progressHeader.setGravity(Gravity.CENTER_VERTICAL);
        TextView transferTitle=heading("Transfer status",17);progressHeader.addView(transferTitle,new LinearLayout.LayoutParams(0,-2,1));
        percent=heading("0%",18);percent.setTextColor(GOLD);progressHeader.addView(percent);transfer.addView(progressHeader);
        status=label("Idle • no transfer started",14,MUTED);add(transfer,status,8);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(100);
        progress.setProgressTintList(ColorStateList.valueOf(GOLD));progress.setProgressBackgroundTintList(ColorStateList.valueOf(BORDER));
        LinearLayout.LayoutParams pp=new LinearLayout.LayoutParams(-1,dp(12));pp.bottomMargin=dp(3);transfer.addView(progress,pp);add(root,transfer,14);

        LinearLayout logs=panel();LinearLayout logHeader=row();logHeader.setGravity(Gravity.CENTER_VERTICAL);
        logHeader.addView(heading("Transfer log",17),new LinearLayout.LayoutParams(0,-2,1));
        copy=button("Copy log",false);copy.setTextSize(12);logHeader.addView(copy,new LinearLayout.LayoutParams(dp(94),dp(44)));add(logs,logHeader,8);
        log=label("No activity yet.",12,MUTED);log.setTypeface(Typeface.MONOSPACE);log.setTextIsSelectable(true);log.setLineSpacing(dp(3),1);
        log.setPadding(dp(12),dp(12),dp(12),dp(12));log.setBackground(shape(0xff12141e,BORDER,10));logs.addView(log,new LinearLayout.LayoutParams(-1,-2));add(root,logs,14);
        add(root,label("EXPERIMENTAL  •  RAM ONLY  •  NOT HARDWARE VALIDATED",10,MUTED),0);
        setContentView(viewport);
        scan.setOnClickListener(v->refresh());
        confirm.setOnCheckedChangeListener((v,checked)->refreshButtons());
        coldReset.setOnCheckedChangeListener((v,checked)->refreshButtons());
        diagnostic.setOnClickListener(v->new AlertDialog.Builder(this)
            .setTitle("Choose diagnostic")
            .setItems(new String[]{"Standard USB test","USB detach test","Temporary file readback test"},(dialog,choice)->{
                if(choice==0){
                    new AlertDialog.Builder(this).setTitle("Standard USB test")
                        .setMessage("Authenticates and returns to Mass Storage without mounting or uploading files.")
                        .setNegativeButton("Cancel",null).setPositiveButton("Test",(d,w)->begin(true)).show();
                }else{
                    boolean probe=choice==2;
                    new AlertDialog.Builder(this).setTitle(probe?"Temporary file readback — diagnostic only":"USB driver detach — diagnostic only")
                        .setMessage("Confirm both SD slots are empty, no camera storage is mounted or in use, and the camera battery was removed for 10–15 seconds before reconnecting. Android may detach its storage driver. "+(probe?"This test mounts the existing temporary service area, writes a random 20 KiB non-executable file, reads it back, and attempts deletion and unmount. No loader, mod pack or activation marker is sent.":"No files are uploaded.")+(probe?" A complete pass enables one experimental RAM install after another battery reset.":" Installation remains locked."))
                        .setNegativeButton("Cancel",null).setPositiveButton("Confirm diagnostic",(d,w)->begin(true,true,probe)).show();
                }
            }).setNegativeButton("Cancel",null).show());
        install.setOnClickListener(v->new AlertDialog.Builder(this)
            .setTitle("Load experimental mods?")
            .setMessage("FIRST EXPERIMENTAL ANDROID RAM INSTALL. Confirm this is the same ILCE-7M3 firmware 4.04 tested above, battery has been removed for 10–15 seconds and reinserted, both SD slots are empty, and no camera storage is mounted. Android may detach its Mass Storage driver. The loader executes before TAR readback; a failure may freeze the camera. Do not unplug, switch off, or force-close the app during transfer. No automatic retries.")
            .setNegativeButton("Cancel",null).setPositiveButton("Accept risk • load RAM",(d,w)->begin(false,true,false)).show());
        copy.setOnClickListener(v->{((android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("A7 III MODS log",history.toString()));Toast.makeText(this,"Log copied",Toast.LENGTH_SHORT).show();});
        IntentFilter filter=new IntentFilter(PERMISSION);filter.addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED);filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);
        if(Build.VERSION.SDK_INT>=33) registerReceiver(receiver,filter,Context.RECEIVER_NOT_EXPORTED);else registerReceiver(receiver,filter);
        receiverRegistered=true;
        diagnosticPassed=false; // Fresh readback required in this app session; never restore an old installation permit.
        if(getPreferences(MODE_PRIVATE).getBoolean(RECOVERY,false)){diagnosticPassed=false;append("Previous operation may have been interrupted. Battery removal and a fresh diagnostic are required.");}
        refresh();
    }
    int dp(int n){return (int)(n*getResources().getDisplayMetrics().density+0.5f);}
    LinearLayout column(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.VERTICAL);return l;}
    LinearLayout row(){LinearLayout l=new LinearLayout(this);l.setOrientation(LinearLayout.HORIZONTAL);return l;}
    GradientDrawable shape(int fill,int stroke,int radius){GradientDrawable bg=new GradientDrawable();bg.setColor(fill);bg.setCornerRadius(dp(radius));if(stroke!=0)bg.setStroke(dp(1),stroke);return bg;}
    LinearLayout panel(){LinearLayout l=column();l.setBackground(shape(PANEL,BORDER,18));l.setPadding(dp(16),dp(14),dp(16),dp(14));return l;}
    void add(LinearLayout l,View v,int bottom){LinearLayout.LayoutParams p=new LinearLayout.LayoutParams(-1,-2);p.bottomMargin=dp(bottom);l.addView(v,p);}
    TextView label(String s,int size,int color){TextView t=new TextView(this);t.setText(s);t.setTextSize(size);t.setTextColor(color);t.setPadding(0,dp(3),0,dp(3));return t;}
    TextView heading(String s,int size){TextView t=label(s,size,INK);t.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));return t;}
    TextView kicker(String s){TextView t=label(s,11,GOLD);t.setLetterSpacing(.10f);t.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));return t;}
    CheckBox check(String s){CheckBox b=new CheckBox(this);b.setText(s);b.setTextColor(INK);b.setTextSize(14);b.setPadding(dp(2),dp(8),dp(2),dp(8));b.setMinHeight(dp(56));b.setButtonTintList(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{android.R.attr.state_checked},new int[]{}},new int[]{0xff666879,GOLD,MUTED}));return b;}
    Button button(String s,boolean primary){
        Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextSize(14);b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setPadding(dp(12),dp(11),dp(12),dp(11));
        StateListDrawable states=new StateListDrawable();
        states.addState(new int[]{-android.R.attr.state_enabled},shape(0xff282b38,0xff3b3d4c,12));
        states.addState(new int[]{},shape(primary?GOLD:0xff222535,primary?GOLD:0xff57536a,12));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33ffffff),states,null));
        b.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{}},new int[]{0xff9296a6,primary?BG:INK}));
        b.setStateListAnimator(null);return b;
    }
    void append(String s){runOnUiThread(()->{history.append(s).append('\n');log.setText(history.toString());});}
    void stage(String s,int pct){runOnUiThread(()->{status.setText(s);progress.setProgress(pct);percent.setText(pct+"%");});append(s);}
    UsbDevice find(int pid)throws IOException{
        UsbDevice selected=null;int sony=0;
        for(UsbDevice d:manager.getDeviceList().values()) if(d.getVendorId()==VID){
            sony++; if(d.getProductId()==pid) selected=d;
        }
        if(sony>1)throw new IOException("Disconnect all other Sony USB devices.");
        return selected;
    }
    boolean packOk=false;
    void refresh(){
        if(busy)return;
        packOk=false;
        try{
            Pack p=Pack.load(getAssets());
            packOk=true;details.setText("SHA-256 verified  •  "+String.format(Locale.US,"%.1f KiB",(p.tar.length+p.lib.length)/1024.0)+"\nMLV2.TAR + libJit.so");details.setTextColor(GREEN);
            UsbDevice d=find(MASS);
            cameraLine.setText(d!=null?"USB detected  •  054C:0C02":find(SERVICE)!=null?"Service mode • cold reset first":"Camera not connected");cameraLine.setTextColor(d!=null?GREEN:AMBER);
        }catch(Exception e){cameraLine.setText("Check failed");cameraLine.setTextColor(AMBER);details.setText(e.getMessage());details.setTextColor(AMBER);}
        refreshButtons();
    }
    void refreshButtons(){
        boolean connected=false;
        try{connected=find(MASS)!=null;}catch(Exception ignored){}
        boolean ready=!busy&&packOk&&connected&&confirm.isChecked()&&coldReset.isChecked();
        install.setEnabled(ready&&diagnosticPassed&&!getPreferences(MODE_PRIVATE).getBoolean(RECOVERY,false));
        diagnostic.setEnabled(ready);scan.setEnabled(!busy);confirm.setEnabled(!busy);coldReset.setEnabled(!busy);
        boolean locked=getPreferences(MODE_PRIVATE).getBoolean(RECOVERY,false);
        gate.setText(busy?"Operation active • keep the cable connected":locked?"Recovery required • cold reset and pass a fresh readback test":diagnosticPassed?"Readback passed • cold reset same camera before one RAM install":"Installation locked • pass temporary file readback first");gate.setTextColor(!busy&&!locked&&diagnosticPassed?GREEN:AMBER);
    }
    void permission(UsbDevice d)throws Exception{
        if(manager.hasPermission(d))return;
        denied="";
        Intent intent=new Intent(PERMISSION).setPackage(getPackageName());
        PendingIntent pi=PendingIntent.getBroadcast(this,d.getDeviceId(),intent,PendingIntent.FLAG_UPDATE_CURRENT|PendingIntent.FLAG_MUTABLE);
        manager.requestPermission(d,pi);
        long deadline=SystemClock.elapsedRealtime()+60000;
        while(SystemClock.elapsedRealtime()<deadline){
            if(manager.hasPermission(d))return;
            if(d.getDeviceName().equals(denied))throw new IOException("USB permission denied");
            if(!manager.getDeviceList().containsKey(d.getDeviceName()))throw new IOException("USB device disconnected during permission request");
            Thread.sleep(200);
        }
        throw new IOException("USB permission timed out");
    }
    UsbDevice awaitService()throws Exception{
        for(int i=0;i<60;i++){Thread.sleep(500);UsbDevice d=find(SERVICE);if(d!=null){Thread.sleep(2000);UsbDevice again=find(SERVICE);if(again!=null)return again;}}
        throw new IOException("Camera did not re-enumerate as 054C:0336");
    }
    // Observe only: never open, claim, authenticate, or retry the stop command here.
    boolean awaitMassStorageReturn() throws Exception {
        long deadline=SystemClock.elapsedRealtime()+15000;
        int stable=0;
        while(SystemClock.elapsedRealtime()<deadline){
            UsbDevice mass=find(MASS);
            UsbDevice service=find(SERVICE);
            if(mass!=null&&service==null){
                if(++stable>=3)return true;
            }else stable=0;
            Thread.sleep(500);
        }
        return false;
    }
    void begin(boolean diagnosticOnly){begin(diagnosticOnly,false);}
    void begin(boolean diagnosticOnly,boolean allowDetach){begin(diagnosticOnly,allowDetach,false);}
    void begin(boolean diagnosticOnly,boolean allowDetach,boolean probe){
        if(probe&&!diagnosticOnly)return;
        if(!diagnosticOnly&&!allowDetach)return;
        if(busy||!confirm.isChecked()||!coldReset.isChecked()||!packOk||(!diagnosticOnly&&(!diagnosticPassed||getPreferences(MODE_PRIVATE).getBoolean(RECOVERY,false))))return;
        // Persistent interlock survives process death; never auto-retry a transfer.
        if(!getPreferences(MODE_PRIVATE).edit().putBoolean(RECOVERY,true).putBoolean("diag_passed",false).commit()){status.setText("Cannot save recovery interlock; operation refused");return;}
        diagnosticPassed=false;
        busy=true;history.setLength(0);log.setText("");refreshButtons();
        wake=((PowerManager)getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"A7IIIMods:Transfer");wake.setReferenceCounted(false);wake.acquire(10*60*1000L);
        new Thread(()->{
            try{
                Pack p=Pack.load(getAssets());
                UsbDevice d=find(MASS);
                if(d==null)throw new IOException("Mass Storage camera not connected");
                stage("Requesting Mass Storage permission",5);permission(d);
                try(Link entry=new Link(manager,d,allowDetach)){
                    append("Mass Storage interface claimed"+(entry.detachedDriver?" (forced kernel detach requested)":" (standard)"));
                    try{entry.start();entry.authenticate(p);append("Mass Storage authentication passed");}finally{entry.stop();}
                }
                stage("Waiting for service-mode camera",15);
                UsbDevice svc=awaitService();append("Service USB detected • 054C:0336");permission(svc);
                boolean clean=true;boolean stopAck=false;byte[] receipt=null;
                try(Link link=new Link(manager,svc)){
                    boolean mounted=false, libAttempt=false, probeAttempt=false;
                    String probePath=null;
                    try{
                        link.start();link.authenticate(p);stage("Service authenticated",25);
                        if(probe){
                            java.security.SecureRandom random=new java.security.SecureRandom();
                            byte[] suffix=new byte[8];random.nextBytes(suffix);
                            probePath="/tmp/jiritsu/lwprobe_"+hex(suffix)+".bin";
                            byte[] testData=new byte[20480];random.nextBytes(testData);
                            stage("Mounting temporary service area",35);
                            mounted=true;link.command(0x4002,new byte[]{0,0});
                            probeAttempt=true;link.upload(probePath,testData);
                            stage("Temporary 20 KiB file uploaded",55);
                            link.path(probePath);
                            byte[] received=link.command(0x4011,new byte[]{0,(byte)255,0});
                            append("Readback length: "+received.length+" / "+testData.length);
                            append("Sent SHA-256: "+hex(MessageDigest.getInstance("SHA-256").digest(testData)));
                            append("Read SHA-256: "+hex(MessageDigest.getInstance("SHA-256").digest(received)));
                            if(!MessageDigest.isEqual(testData,received))throw new IOException("Temporary file readback mismatch");
                            stage("Temporary file byte-for-byte verified",75);
                        }else if(!diagnosticOnly){
                        mounted=true;link.command(0x4002,new byte[]{0,0});
                        stage("Uploading executable RAM bootstrap",28);
                        libAttempt=true;link.upload("/tmp/jiritsu/libJit.so",p.lib);
                        link.path("/tmp/jiritsu/libJit.so");link.command(0x4012,new byte[]{0});libAttempt=false;
                        Thread.sleep(1500);
                        SafeTransfer.stageAndActivate(new SafeTransfer.Io(){
                            public void upload(String path,byte[] data)throws Exception{link.upload(path,data);}
                            public byte[] readFile(String path)throws Exception{link.path(path);return link.command(0x4011,new byte[]{0,(byte)255,0});}
                            public void progress(int done,int total){stage("Verified camera chunk "+done+"/"+total,30+55*done/total);}
                        },p.tar);
                        stage("Activation marker sent • awaiting receipt",90);
                        Thread.sleep(3000);
                        try{
                            link.path(SafeTransfer.PREFIX+"receipt");
                            receipt=link.command(0x4011,new byte[]{0,(byte)255,0});
                            append("Camera receipt: "+new String(receipt,StandardCharsets.UTF_8));
                        }catch(Exception ex){append("Receipt unavailable: "+ex.getMessage());}
                        }
                    }finally{
                        if(probeAttempt&&link.healthy)try{
                            link.path(probePath);link.command(0x4012,new byte[]{0});
                            append("Temporary file deletion acknowledged");
                        }catch(Exception ex){clean=false;append("Temporary file deletion not confirmed: "+ex.getMessage());}
                        if(libAttempt&&link.healthy)try{link.path("/tmp/jiritsu/libJit.so");link.command(0x4012,new byte[]{0});}catch(Exception ex){clean=false;append("Cleanup delete failed: "+ex.getMessage());}
                        if(mounted&&link.healthy)try{link.command(0x4002,new byte[]{0,1});if(probe)append("Temporary service area unmount acknowledged");}catch(Exception ex){clean=false;append("Unmount failed: "+ex.getMessage());}
                        if(!link.healthy){clean=false;append("USB stream uncertain: no more file commands attempted.");}
                        stopAck=link.stop();
                        append(stopAck?"Service stop control acknowledged":"Service stop control not acknowledged; checking USB return after closing interface.");
                    }
                }
                {
                    boolean returned=awaitMassStorageReturn();
                    append(returned?"USB return verified: 054C:0C02 present, 054C:0336 absent":"USB return not verified: Mass Storage did not return stably within 15 seconds");
                    clean=clean&&returned;
                }
                if(diagnosticOnly&&clean&&probe){
                    if(!getPreferences(MODE_PRIVATE).edit().putBoolean(RECOVERY,false).putBoolean("diag_passed",false).commit())throw new IOException("Could not save diagnostic result");
                    runOnUiThread(()->diagnosticPassed=true);
                    stage("Readback passed • one RAM install available",100);
                    append("No mod files uploaded. Cold-reset the same camera by removing the battery for 10–15 seconds; reconnect and confirm the checklist. Permit is single-use and valid only in this app session.");
                }else if(diagnosticOnly&&clean){
                    stage("USB diagnostic passed • installation locked",100);
                    append("No mod files uploaded. Pass a fresh temporary file readback to enable one experimental RAM install.");
                }else if(!diagnosticOnly&&clean&&SafeTransfer.receiptOk(receipt)){
                    stage("Verified install receipt received",100);
                    append("Check MENU tab 7 manually. Battery removal and a fresh diagnostic are required before another installation.");
                }else{
                    stage("Outcome unverified • recovery required",100);
                    append("Do not retry. Disconnect after transfer stops, switch off and remove battery for 10–15 seconds. Run a fresh diagnostic.");
                }
            }catch(Exception e){stage("Stopped: "+e.getMessage(),0);append("Do not retry automatically. If camera is unresponsive, disconnect only after transfer has stopped, switch off and remove battery for 10–15 seconds.");}
            finally{if(wake!=null&&wake.isHeld())wake.release();runOnUiThread(()->{busy=false;confirm.setChecked(false);coldReset.setChecked(false);refreshButtons();});}
        },"camera-usb").start();
    }
    @Override public void onBackPressed(){if(!busy)super.onBackPressed();else Toast.makeText(this,"Transfer in progress",Toast.LENGTH_SHORT).show();}
    @Override protected void onDestroy(){if(receiverRegistered)unregisterReceiver(receiver);super.onDestroy();}

    static byte[] bytes(AssetManager a,String name)throws IOException{
        try(InputStream in=a.open(name);ByteArrayOutputStream out=new ByteArrayOutputStream()){
            byte[] buf=new byte[8192];int n;while((n=in.read(buf))!=-1){out.write(buf,0,n);if(out.size()>4*1024*1024)throw new IOException("Asset too large");}return out.toByteArray();
        }
    }
    static String hex(byte[] data){StringBuilder s=new StringBuilder();for(byte b:data)s.append(String.format(Locale.US,"%02x",b&255));return s.toString();}
    static final class Pack{
        byte[] lib,tar;byte[][] sha1=new byte[3][],sha256=new byte[3][];
        static Pack load(AssetManager a)throws Exception{
            Pack p=new Pack();Properties prop=new Properties();try(InputStream in=a.open("pack.properties")){prop.load(in);}
            if(!"ILCE-7M3".equals(prop.getProperty("target"))||!"4.04".equals(prop.getProperty("firmware")))throw new IOException("Unsupported pack");
            p.tar=verified(a,prop,"MLV2.TAR");p.lib=verified(a,prop,"libJit.so");
            for(int i=0;i<3;i++){p.sha1[i]=bytes(a,"Sha1_"+i+".bin");p.sha256[i]=bytes(a,"Sha256_"+i+".bin");}
            return p;
        }
        static byte[] verified(AssetManager a,Properties p,String name)throws Exception{
            byte[] data=bytes(a,name);
            if(data.length!=Integer.parseInt(p.getProperty(name+".bytes"))||!hex(MessageDigest.getInstance("SHA-256").digest(data)).equals(p.getProperty(name+".sha256")))throw new IOException("Hash mismatch: "+name);
            return data;
        }
    }
    static ByteBuffer le(int n){return ByteBuffer.allocate(n).order(ByteOrder.LITTLE_ENDIAN);}
    static ByteBuffer readLE(byte[] b){return ByteBuffer.wrap(b).order(ByteOrder.LITTLE_ENDIAN);}
    static byte[] join(byte[] a,byte[] b){byte[] x=Arrays.copyOf(a,a.length+b.length);System.arraycopy(b,0,x,a.length,b.length);return x;}
    // Sony-PMCA-RE protocol, ported from pmca/usb/sony.py, crypto.py and generic/libusb.py.
    // Upstream: ma1co/sony-pmca-re (MIT); existing repository notices apply.
    static final class Link implements AutoCloseable{
        final UsbDeviceConnection conn;final UsbInterface intf;final UsbEndpoint in,out;final int pid;int sequence=1;boolean healthy=true;
        boolean detachedDriver=false;
        Link(UsbManager m,UsbDevice d)throws IOException{this(m,d,false);}
        Link(UsbManager m,UsbDevice d,boolean allowDetach)throws IOException{
            pid=d.getProductId();
            if(d.getVendorId()!=VID||(pid!=MASS&&pid!=SERVICE)||d.getInterfaceCount()==0)throw new IOException("Unexpected USB device");
            intf=d.getInterface(0);UsbEndpoint i=null,o=null;
            for(int n=0;n<intf.getEndpointCount();n++){UsbEndpoint e=intf.getEndpoint(n);if(e.getType()==UsbConstants.USB_ENDPOINT_XFER_BULK){if(e.getDirection()==UsbConstants.USB_DIR_IN&&i==null)i=e;if(e.getDirection()==UsbConstants.USB_DIR_OUT&&o==null)o=e;}}
            if(i==null||o==null)throw new IOException("Missing bulk endpoints");
            in=i;out=o;conn=m.openDevice(d);
            if(conn==null)throw new IOException("Unable to open USB device");
            if(!conn.claimInterface(intf,false)){
                if(!allowDetach||pid!=MASS){conn.close();throw new IOException("Cannot claim interface 0 without force. Standard mode does not detach the kernel driver.");}
                if(!conn.claimInterface(intf,true)){conn.close();throw new IOException("USB detach diagnostic: Android refused forced interface claim");}
                detachedDriver=true;
            }
        }
        void write(byte[] data)throws IOException{
            int n=conn.bulkTransfer(out,data,data.length,TIMEOUT);
            if(n!=data.length)throw new IOException("Bulk write incomplete: "+n+"/"+data.length);
        }
        byte[] read(int n)throws IOException{
            byte[] b=new byte[n];int done=0;
            while(done<n){int k=conn.bulkTransfer(in,b,done,n-done,TIMEOUT);if(k<=0)throw new IOException("Bulk read failed "+done+"/"+n);done+=k;}
            return b;
        }
        boolean control(int value,int index){return conn.controlTransfer(0x43,1,value,index,null,0,TIMEOUT)>=0;}
        void start(){control(0x37ff,0xd7aa);}
        boolean stop(){return control(0xc800,0x2855);}
        byte[] auth(int cmd,byte[] data)throws IOException{
            if(data.length>512)throw new IOException("Auth packet too large");
            ByteBuffer b=ByteBuffer.allocate(516).order(ByteOrder.BIG_ENDIAN);b.putShort((short)~cmd).putShort((short)0).put(data);write(b.array());return read(516);
        }
        static int ret(byte[] data){ByteBuffer b=ByteBuffer.wrap(data).order(ByteOrder.BIG_ENDIAN);return ((~b.getShort())&65535)-(b.getShort()&65535);}
        void authenticate(Pack p)throws Exception{
            for(int i=0;i<3;i++){
                byte[] response=auth(1,new byte[0]);int r=ret(response);
                if(r!=2&&r!=8)throw new IOException("Unexpected auth challenge "+r);
                byte[] challenge=Arrays.copyOfRange(response,4,response.length);
                byte[] payload=pid==SERVICE?join(challenge,r==2?p.sha1[i]:p.sha256[i]):Arrays.copyOf(challenge,4);
                byte[] digest=r==2?faultySha1(payload):MessageDigest.getInstance("SHA-256").digest(payload);
                if(ret(auth(3,join(new byte[]{1},digest)))!=4)throw new IOException("Authentication response rejected");
            }
            byte[] result=auth(5,new byte[0]);
            if(ret(result)!=6||result[4]!=1)throw new IOException("Service authentication failed");
        }
        byte[] command(int code,byte[] body)throws IOException{
            if(!healthy)throw new IOException("USB stream state uncertain; refusing commands");
            try{return commandInternal(code,body);}catch(DeviceStatus e){throw e;}catch(IOException|RuntimeException e){healthy=false;throw e;}
        }
        static final class DeviceStatus extends IOException{DeviceStatus(String s){super(s);}}
        byte[] commandInternal(int code,byte[] body)throws IOException{
            if(pid!=SERVICE)throw new IOException("Commands require service mode");
            if(code!=0x4002&&code!=0x400f&&code!=0x4010&&code!=0x4011&&code!=0x4012)throw new IOException("Disallowed command");
            byte[] packet=le(4+body.length).putShort((short)0x1001).putShort((short)code).put(body).array();
            write(le(12+packet.length).putInt(packet.length).putShort((short)0x40).putShort((short)sequence).putInt(0).put(packet).array());
            ByteArrayOutputStream received=new ByteArrayOutputStream();int response=0;
            while(true){
                ByteBuffer h=readLE(read(12));int size=h.getInt();h.getShort();int seq=h.getShort()&65535;h.get();h.get();h.get();response=h.get()&255;
                if(seq!=sequence||size<0||size>4*1024*1024)throw new IOException("Invalid Senser response header");
                int left=Math.min(size,0x100000);
                while(left>0){byte[] b=read(Math.min(left,0x8000));received.write(b,0,b.length);left-=b.length;if(received.size()>4*1024*1024)throw new IOException("Response exceeds limit");}
                if(size<=0x100000)break;
            }
            sequence=(sequence+1)&65535;
            byte[] data=received.toByteArray();
            if(response!=0||data.length<4)throw new IOException("Senser envelope error "+response);
            int status=readLE(data).getInt();
            if(status!=0)throw new DeviceStatus(String.format(Locale.US,"Jiritsu %04x failed: %08x",code,status));
            return Arrays.copyOfRange(data,4,data.length);
        }
        void path(String p)throws IOException{
            if(!p.equals("/tmp/jiritsu/libJit.so")&&!p.matches("/tmp/jiritsu/lwprobe_[0-9a-f]{16}[.]bin")&&!p.matches("/tmp/jiritsu/\\.\\./\\.\\./tmp_bt/mlv2/(p[0-9]{3}|usb_ready|receipt)"))throw new IOException("Unexpected remote path");
            command(0x400f,join(new byte[]{0},join(p.getBytes(StandardCharsets.US_ASCII),new byte[]{0})));
        }
        void upload(String p,byte[] data)throws IOException{path(p);command(0x4010,join(new byte[]{0,(byte)255,0},data));}
        @Override public void close(){try{conn.releaseInterface(intf);}finally{conn.close();}}
    }
    static byte[] faultySha1(byte[] data){
        int padded=((data.length+9+63)/64)*64;
        ByteBuffer msg=ByteBuffer.allocate(padded).order(ByteOrder.BIG_ENDIAN);msg.put(data).put((byte)0x80);msg.position(padded-8);msg.putLong((data.length&31)*8L);msg.rewind();
        int h0=0x67452301,h1=0xefcdab89,h2=0x98badcfe,h3=0x10325476,h4=0xc3d2e1f0;
        int[] w=new int[80];
        while(msg.hasRemaining()){
            for(int j=0;j<16;j++)w[j]=msg.getInt();
            for(int j=16;j<80;j++)w[j]=Integer.rotateLeft(w[j-3]^w[j-8]^w[j-14]^w[j-16],1);
            int a=h0,b=h1,c=h2,d=h3,e=h4;
            for(int j=0;j<80;j++){
                int f,k;if(j<20){f=d^(b&(c^d));k=0x5a827999;}else if(j<40){f=b^c^d;k=0x6ed9eba1;}else if(j<60){f=(b&c)|(b&d)|(c&d);k=0x8f1bbcdc;}else{f=b^c^d;k=0xca62c1d6;}
                int t=Integer.rotateLeft(a,5)+f+e+k+w[j];e=d;d=c;c=Integer.rotateLeft(b,30);b=a;a=t;
            }
            h0+=a;h1+=b;h2+=c;h3+=d;h4+=e;
        }
        return ByteBuffer.allocate(20).putInt(h0).putInt(h1).putInt(h2).putInt(h3).putInt(h4).array();
    }
}
