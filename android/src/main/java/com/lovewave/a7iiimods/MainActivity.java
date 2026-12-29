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

public final class MainActivity extends Activity {
    static final int VID=0x054c, MASS=0x0c02, SERVICE=0x0336, TIMEOUT=5000;
    static final String PERMISSION="com.lovewave.a7iiimods.USB_PERMISSION";
    UsbManager manager;
    TextView status, log, percent, cameraLine, resultSummary;
    Button install;
    ScrollView mainScreen;
    TextView safetyHelp;
    boolean sessionAcknowledged=false, safetyPageVisible=false;
    boolean safetyConfirmed=false, resetConfirmed=false;
    boolean promptOpen=false;
    // One explicit Apply action authorizes one transfer and at most one receipt-only follow-up.
    boolean autoVerify=false, sawDisconnect=false;
    final Handler ui=new Handler(Looper.getMainLooper());
    final Runnable reconnectTimeout=()->{if(autoVerify&&!this.busy){autoVerify=false;sawDisconnect=false;stage("Payload delivered • installation verification pending",100);if(live())refresh();}};
    static final int BG=0xff10111b, PANEL=0xff1b1d2b, BORDER=0xff35384a, GOLD=0xffe8c98e, INK=0xfff7f4ef, MUTED=0xffabb1c4, GREEN=0xff89d6ad, AMBER=0xffffcc82;
    static final String PENDING="activation_pending";
    static final String LOG_ARCHIVE="operation_history_v1";
    static final int LOG_CAP=96000;
    static final String LAST_STATUS="last_status_v1";
    PowerManager.WakeLock wake;
    boolean diagnosticPassed=false;
    static final String RECOVERY="recovery_required";
    ProgressBar progress;
    volatile boolean busy=false;
    volatile String denied="";
    final StringBuilder history=new StringBuilder();
    boolean receiverRegistered=false;
    final Runnable reconnectCheck=()->{
        if(!live()||busy||!autoVerify||!sawDisconnect||!connectedNow())return;
        autoVerify=false;sawDisconnect=false;ui.removeCallbacks(reconnectTimeout);
        safetyConfirmed=true;readReceiptOnly();
    };
    final BroadcastReceiver receiver=new BroadcastReceiver(){
        @Override public void onReceive(Context c,Intent i){
            if(PERMISSION.equals(i.getAction())){
                UsbDevice d=i.getParcelableExtra(UsbManager.EXTRA_DEVICE);
                if(d!=null && !i.getBooleanExtra(UsbManager.EXTRA_PERMISSION_GRANTED,false)) denied=d.getDeviceName();
            } else if(!busy&&live()){
                if(autoVerify&&UsbManager.ACTION_USB_DEVICE_DETACHED.equals(i.getAction())){
                    UsbDevice d=i.getParcelableExtra(UsbManager.EXTRA_DEVICE);
                    if(d!=null&&d.getVendorId()==VID&&d.getProductId()==MASS&&!connectedNow())sawDisconnect=true;
                }
                refresh();
                if(autoVerify&&sawDisconnect&&connectedNow()){
                    ui.removeCallbacks(reconnectCheck);ui.postDelayed(reconnectCheck,2500);
                }
            }
        }
    };
    @Override public void onCreate(Bundle b){
        super.onCreate(b);
        manager=(UsbManager)getSystemService(USB_SERVICE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        ScrollView viewport=viewport();
        mainScreen=viewport;
        LinearLayout root=column();root.setGravity(Gravity.CENTER_VERTICAL|Gravity.CENTER_HORIZONTAL);root.setPadding(dp(24),dp(24),dp(24),dp(24));viewport.addView(root,new ScrollView.LayoutParams(-1,-2));

        TextView title=heading(BuildConfig.CINEMA_PACK?"A7 III FINAL MODS":"A7 III MODS",28);title.setGravity(Gravity.CENTER);add(root,title,4);
        TextView version=label("Firmware 4.04 · "+BuildConfig.VERSION_NAME,13,MUTED);version.setGravity(Gravity.CENTER);add(root,version,24);
        cameraLine=heading("Checking USB…",17);cameraLine.setGravity(Gravity.CENTER);add(root,cameraLine,16);
        install=button(BuildConfig.CINEMA_PACK?"Apply Final Mods":"Apply Mods",true);add(root,install,22);
        LinearLayout progressHeader=row();progressHeader.setGravity(Gravity.CENTER_VERTICAL);
        status=label("Ready",15,INK);progressHeader.addView(status,new LinearLayout.LayoutParams(0,-2,1));
        percent=label("",13,MUTED);progressHeader.addView(percent);add(root,progressHeader,8);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);progress.setMax(100);
        progress.setProgressTintList(ColorStateList.valueOf(GOLD));progress.setProgressBackgroundTintList(ColorStateList.valueOf(BORDER));
        root.addView(progress,new LinearLayout.LayoutParams(-1,dp(8)));
        resultSummary=label("",13,MUTED);resultSummary.setLineSpacing(dp(3),1);resultSummary.setGravity(Gravity.CENTER);add(root,resultSummary,16);
        LinearLayout links=row();links.setGravity(Gravity.CENTER);
        TextView help=label("Technical log",12,MUTED);help.setGravity(Gravity.CENTER);help.setPaintFlags(help.getPaintFlags()|android.graphics.Paint.UNDERLINE_TEXT_FLAG);help.setPadding(dp(10),dp(12),dp(10),dp(12));links.addView(help);
        safetyHelp=label("Safety requirements",12,MUTED);safetyHelp.setGravity(Gravity.CENTER);safetyHelp.setPaintFlags(safetyHelp.getPaintFlags()|android.graphics.Paint.UNDERLINE_TEXT_FLAG);safetyHelp.setPadding(dp(10),dp(12),dp(10),dp(12));links.addView(safetyHelp);
        add(root,links,0);
        safetyHelp.setOnClickListener(v->{if(!busy&&!autoVerify&&!promptOpen)showSafetyScreen(false);});
        // Keep the full log internally; display it only on demand.
        log=label("",12,MUTED);
        help.setOnClickListener(v->showLog());
        install.setOnClickListener(v->applyMods());
        showSafetyScreen(true);
        IntentFilter filter=new IntentFilter(PERMISSION);filter.addAction(UsbManager.ACTION_USB_DEVICE_ATTACHED);filter.addAction(UsbManager.ACTION_USB_DEVICE_DETACHED);
        if(Build.VERSION.SDK_INT>=33) registerReceiver(receiver,filter,Context.RECEIVER_NOT_EXPORTED);else registerReceiver(receiver,filter);
        receiverRegistered=true;
        diagnosticPassed=false; // Never restore an old installation permit.
        String saved=getPreferences(MODE_PRIVATE).getString(LOG_ARCHIVE,"");
        if(!saved.isEmpty()){history.append(saved.substring(Math.max(0,saved.length()-12000)));log.setText(history.toString());}
        String last=getPreferences(MODE_PRIVATE).getString(LAST_STATUS,"Idle • no transfer started");
        status.setText(shortStatus(last));renderSummary(last);
        if(getPreferences(MODE_PRIVATE).getBoolean(PENDING,false)){status.setText("Verification pending");resultSummary.setText("Tap Apply Mods to finish verification without reinstalling.");resultSummary.setVisibility(View.VISIBLE);append("Previous activation may have been sent. Apply Mods resumes receipt-only verification unless you explicitly confirm a fresh cold reset.");}
        else if(getPreferences(MODE_PRIVATE).getBoolean(RECOVERY,false)){append("Recovery lock active. Cold reset required before another installation.");}
        refresh();
    }
    // Consent is a session-only gate, never a persisted authorization to install.
    ScrollView viewport(){
        ScrollView view=new ScrollView(this);
        view.setFillViewport(true);view.setBackgroundColor(BG);view.setClipToPadding(false);
        if(Build.VERSION.SDK_INT>=30)view.setOnApplyWindowInsetsListener((v,insets)->{
            android.graphics.Insets i=insets.getInsets(WindowInsets.Type.systemBars()|WindowInsets.Type.displayCutout());
            v.setPadding(i.left,i.top,i.right,i.bottom);return insets;
        });
        return view;
    }
    void showSafetyScreen(boolean required){
        if(!required&&(busy||autoVerify||promptOpen||!sessionAcknowledged))return;
        safetyPageVisible=true;
        ScrollView screen=viewport();
        LinearLayout root=column();root.setGravity(Gravity.CENTER_HORIZONTAL);root.setPadding(dp(24),dp(22),dp(24),dp(24));
        screen.addView(root,new ScrollView.LayoutParams(-1,-2));
        TextView title=heading("A7 III MODS",26);title.setGravity(Gravity.CENTER);add(root,title,14);
        add(root,kicker("BEFORE YOU CONTINUE"),6);
        TextView intro=heading("Safety and disclaimer",22);add(root,intro,8);
        TextView disclaimer=label("This is unofficial, experimental software, not affiliated with or endorsed by Sony. It is provided AS IS, without warranty. Use it at your own risk. To the extent permitted by applicable law, the creator and contributors disclaim liability for camera damage, lost or corrupted footage, recording failures, and other losses. RAM-only installation is designed to be reversible but is not a guarantee of safety.",14,INK);
        disclaimer.setLineSpacing(dp(3),1);add(root,disclaimer,14);
        LinearLayout requirements=panel();
        add(requirements,heading("Camera requirements",17),6);
        for(String item:new String[]{"Sony ILCE-7M3 (A7 III), firmware 4.04 ONLY","Bluetooth OFF (power-cycle if it was on)","USB Connection: Mass Storage","Sufficient battery charge","Both SD cards removed; camera storage unmounted on phone","Reliable USB OTG data cable","Full cold reset before every new installation"}){
            LinearLayout line=row();line.setGravity(Gravity.TOP);
            TextView dot=label("•",15,GOLD);line.addView(dot,new LinearLayout.LayoutParams(dp(20),-2));
            TextView itemView=label(item,14,INK);line.addView(itemView,new LinearLayout.LayoutParams(0,-2,1));add(requirements,line,2);
        }
        add(requirements,label("Check the model, firmware and settings yourself; USB detection does not confirm them.",12,MUTED),6);
        add(requirements,heading("Full cold reset",15),4);
        add(requirements,label("Stop recording and disconnect USB only after transfer ends. Power OFF, remove the battery, switch ON for 5 seconds, switch OFF, wait 10 seconds, reinsert the battery, then power ON. Confirm stock operation before applying a new pack. If verification alone is pending, finish receipt verification first without cold-resetting or reinstalling.",13,MUTED),0);
        add(root,requirements,12);
        LinearLayout caution=panel();
        TextView warning=label("Never disconnect USB, remove the battery, or close the app during a transfer. Back up your footage and test before important shoots. Restarts and other failures may still occur.",13,AMBER);add(caution,warning,BuildConfig.CINEMA_PACK?8:0);
        if(BuildConfig.CINEMA_PACK){
            add(caution,heading("Mod compatibility",15),4);
            add(caution,label("Use MODS Control in Tab 7 (or half-shutter to exit). Open Gate: NTSC XAVC S 4K 24p and HD 24/30/60/120p; toggle from Playback or a photo mode and check Playback after power cycles. XAVC S-I (All-I / 300M) and Pro 422 Advanced are mutually exclusive. After enabling 6K 24p/30p, power OFF 5s and ON before recording. Desqueeze and False Color are LCD-only; Cinema HUD wires Cine View and hidden Sony Info together. Disconnect after transfer and open MENU once to start the mods.",13,MUTED),0);
        }
        add(root,caution,16);
        Button next=button(required?"Continue":"Back to installer",true);
        if(required){
            CheckBox confirm=new CheckBox(this);
            confirm.setText("I understand the risks and confirm that I will meet all camera requirements before applying mods.");
            confirm.setTextSize(14);confirm.setTextColor(INK);confirm.setButtonTintList(ColorStateList.valueOf(GOLD));confirm.setGravity(Gravity.TOP);
            confirm.setChecked(false);add(root,confirm,12);
            next.setEnabled(false);
            confirm.setOnCheckedChangeListener((v,checked)->next.setEnabled(checked));
            next.setOnClickListener(v->{if(!confirm.isChecked())return;sessionAcknowledged=true;returnToInstaller();});
        }else next.setOnClickListener(v->returnToInstaller());
        add(root,next,8);
        setContentView(screen);
        if(Build.VERSION.SDK_INT>=20)screen.requestApplyInsets();
        refreshButtons();
    }
    void returnToInstaller(){
        if(!sessionAcknowledged)return;
        safetyPageVisible=false;
        setContentView(mainScreen);
        mainScreen.requestApplyInsets();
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
    Button button(String s,boolean primary){
        Button b=new Button(this);b.setText(s);b.setAllCaps(false);b.setTextSize(14);b.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));b.setMinHeight(dp(48));b.setMinimumHeight(dp(48));b.setPadding(dp(12),dp(11),dp(12),dp(11));
        StateListDrawable states=new StateListDrawable();
        states.addState(new int[]{-android.R.attr.state_enabled},shape(0xff282b38,0xff3b3d4c,12));
        states.addState(new int[]{},shape(primary?GOLD:0xff222535,primary?GOLD:0xff57536a,12));
        b.setBackground(new RippleDrawable(ColorStateList.valueOf(0x33ffffff),states,null));
        b.setTextColor(new ColorStateList(new int[][]{new int[]{-android.R.attr.state_enabled},new int[]{}},new int[]{0xff9296a6,primary?BG:INK}));
        b.setStateListAnimator(null);return b;
    }
    void append(String s){runOnUiThread(()->{history.append(s).append('\n');if(history.length()>16000)history.delete(0,history.length()-16000);log.setText(history.toString());
        android.content.SharedPreferences p=getPreferences(MODE_PRIVATE);String old=p.getString(LOG_ARCHIVE,"")+s+"\n";if(old.length()>LOG_CAP)old=old.substring(old.length()-LOG_CAP);p.edit().putString(LOG_ARCHIVE,old).apply();});}
    String shortStatus(String s){
        if(s.startsWith("Installation receipt verified")||s.startsWith("Verified install receipt"))return "Mods applied successfully";
        if(s.startsWith("Payload delivered"))return "Mod files sent successfully";
        if(s.startsWith("Readback passed"))return "Safety check passed";
        if(s.startsWith("Verified camera chunk "))return "Checking mod files "+s.substring("Verified camera chunk ".length());
        if(s.startsWith("Activation marker sent"))return "Starting MODS";
        if(s.startsWith("Uploading executable"))return "Loading RAM installer";
        if(s.startsWith("Reading existing"))return "Checking installation";
        if(s.startsWith("Stopped:")||s.startsWith("Receipt verification stopped:"))return "Operation stopped • see log";
        return s;
    }
    void renderSummary(String s){
        String message="";
        int color=MUTED;
        if(s.startsWith("Installation receipt verified")||s.startsWith("Verified install receipt")){
            message="MODS installed · settings reported unchanged.";color=GREEN;
        }else if(s.startsWith("Payload delivered")){
            message="Disconnect USB to use MODS. Keep the battery inserted. Reconnect after MODS appears for automatic receipt verification.";
        }else if(s.startsWith("Readback passed")){
            message="Full cold reset: power OFF, remove battery, switch ON for 5s, switch OFF, wait 10s, reinsert battery, power ON, and reconnect USB.";color=GREEN;
        }else if(s.startsWith("Stopped:")||s.startsWith("Receipt verification stopped:")||s.startsWith("Outcome unverified")||s.startsWith("Receipt incomplete")){
            message="Do not retry automatically. Open the technical log for the reason and recovery instructions.";color=AMBER;
        }
        resultSummary.setText(message);resultSummary.setTextColor(color);resultSummary.setVisibility(message.isEmpty()?View.GONE:View.VISIBLE);
        status.setTextColor(color==GREEN?GREEN:color==AMBER?AMBER:INK);
    }
    void stage(String s,int pct){runOnUiThread(()->{status.setText(shortStatus(s));renderSummary(s);progress.setProgress(pct);percent.setText(pct+"%");getPreferences(MODE_PRIVATE).edit().putString(LAST_STATUS,s).apply();if(live()&&(s.startsWith("Installation receipt verified")||s.startsWith("Verified install receipt")))Toast.makeText(this,"Mods applied successfully",Toast.LENGTH_LONG).show();});append(s);}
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
            Pack.load(getAssets());packOk=true;
            UsbDevice d=find(MASS);
            cameraLine.setText(d!=null?"Camera connected":find(SERVICE)!=null?"Camera in service mode":"Connect camera via USB");
            cameraLine.setTextColor(d!=null?GREEN:MUTED);
        }catch(Exception e){cameraLine.setText("Connection or pack check failed");cameraLine.setTextColor(AMBER);append("Preflight: "+e.getMessage());}
        refreshButtons();
    }
    void refreshButtons(){
        boolean connected=false;
        try{connected=find(MASS)!=null;}catch(Exception ignored){}
        install.setEnabled(sessionAcknowledged&&!safetyPageVisible&&!busy&&!promptOpen&&!autoVerify&&packOk&&connected);
        install.setText(busy?"Applying…":autoVerify?"Awaiting reconnect…":BuildConfig.CINEMA_PACK?"Apply Final Mods":"Apply Mods");
        if(safetyHelp!=null)safetyHelp.setEnabled(!busy&&!autoVerify&&!promptOpen);
    }
    void showLog(){
        TextView view=label(getPreferences(MODE_PRIVATE).getString(LOG_ARCHIVE,"No activity yet."),12,INK);
        view.setTypeface(Typeface.MONOSPACE);view.setTextIsSelectable(true);view.setPadding(dp(16),dp(8),dp(16),dp(8));
        ScrollView scroll=new ScrollView(this);scroll.addView(view);
        new AlertDialog.Builder(this).setTitle("Technical log").setView(scroll)
            .setNegativeButton("Close",null)
            .setNeutralButton("Copy",(d,w)->((android.content.ClipboardManager)getSystemService(CLIPBOARD_SERVICE)).setPrimaryClip(ClipData.newPlainText("A7 III MODS log",view.getText())))
            .setPositiveButton("Share",(d,w)->{Intent send=new Intent(Intent.ACTION_SEND);send.setType("text/plain");send.putExtra(Intent.EXTRA_TEXT,view.getText().toString());startActivity(Intent.createChooser(send,"Share log"));}).show();
    }
    boolean live(){return !isFinishing()&&!isDestroyed();}
    boolean connectedNow(){try{return find(MASS)!=null;}catch(Exception e){return false;}}
    void showStep(AlertDialog.Builder builder){
        if(!live()||busy||promptOpen)return;
        promptOpen=true;refreshButtons();
        AlertDialog dialog=builder.create();
        dialog.setOnDismissListener(d->{promptOpen=false;if(live())refresh();});
        dialog.show();
    }
    void applyMods(){
        if(!sessionAcknowledged||safetyPageVisible||busy||promptOpen||autoVerify||!packOk||!connectedNow())return;
        if(getPreferences(MODE_PRIVATE).getBoolean(PENDING,false)){
            // Exceptional recovery path: never send another executable if activation may have happened.
            showStep(new AlertDialog.Builder(this).setTitle("Previous installation pending")
                .setMessage("If MODS is still visible, read the receipt without reinstalling. If you have already disconnected, performed a full cold reset (power OFF, remove battery, switch ON 5s, switch OFF, wait 10s, reinsert, power ON) and confirmed stock operation, start a fresh install instead.")
                .setNegativeButton("Cancel",null)
                .setNeutralButton("Cold-reset done",(d,w)->{
                    if(!connectedNow())return;
                    if(!getPreferences(MODE_PRIVATE).edit().putBoolean(PENDING,false).commit()){stage("Cannot save recovery state",0);return;}
                    startDirect();
                }).setPositiveButton("Read receipt",(d,w)->{if(connectedNow()){safetyConfirmed=true;readReceiptOnly();}}));
            return;
        }
        String last=getPreferences(MODE_PRIVATE).getString(LAST_STATUS,"");
        boolean recovery=getPreferences(MODE_PRIVATE).getBoolean(RECOVERY,false);
        boolean previousVerified=last.startsWith("Installation receipt verified")||last.startsWith("Verified install receipt");
        if(recovery&&!previousVerified){
            showStep(new AlertDialog.Builder(this).setTitle("Recovery required")
                .setMessage("Previous operation did not finish normally. Disconnect after transfer stops, power OFF, remove battery, switch ON 5s, switch OFF, wait 10s, reinsert, power ON, confirm normal stock operation and reconnect. No SD cards or mounted storage.")
                .setNegativeButton("Cancel",null).setPositiveButton("Cold-reset done",(d,w)->{if(connectedNow())startDirect();}));
            return;
        }
        // Session acknowledgment plus explicit Apply authorizes a new transfer; recovery interlocks remain.
        startDirect();
    }
    void startDirect(){
        if(!sessionAcknowledged||safetyPageVisible||busy||!packOk||!connectedNow())return;
        safetyConfirmed=true;resetConfirmed=true;
        begin(false,true,false);
    }
    void waitForReceiptReconnect(){
        if(!live()||busy)return;
        autoVerify=true;sawDisconnect=!connectedNow();
        ui.removeCallbacks(reconnectTimeout);ui.postDelayed(reconnectTimeout,5*60*1000L);
        refreshButtons();
        // Transfer complete is shown inline; success toast is reserved for a verified receipt.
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
        if(!sessionAcknowledged||safetyPageVisible||busy||!safetyConfirmed||!resetConfirmed||!packOk||(!diagnosticOnly&&getPreferences(MODE_PRIVATE).getBoolean(PENDING,false)))return;
        // Persistent interlock survives process death; never auto-retry a transfer.
        if(!getPreferences(MODE_PRIVATE).edit().putBoolean(RECOVERY,true).putBoolean(PENDING,false).putBoolean("diag_passed",false).commit()){status.setText("Cannot save recovery interlock; operation refused");return;}
        diagnosticPassed=false;
        safetyConfirmed=false;resetConfirmed=false;
        busy=true;history.setLength(0);log.setText("");append("\n=== "+new java.util.Date()+" • "+(probe?"READBACK":diagnosticOnly?"USB TEST":"RAM INSTALL")+" ===");refreshButtons();
        wake=((PowerManager)getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"A7IIIMods:Transfer");wake.setReferenceCounted(false);wake.acquire(10*60*1000L);
        new Thread(()->{
            boolean nextReceipt=false;
            try{
                Pack p=Pack.load(getAssets());
                append("Payload SHA-256: "+hex(MessageDigest.getInstance("SHA-256").digest(p.tar)));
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
                            public void upload(String path,byte[] data)throws Exception{
                                if(path.equals(SafeTransfer.PREFIX+"usb_ready")&&!getPreferences(MODE_PRIVATE).edit().putBoolean(PENDING,true).commit())throw new IOException("Cannot persist activation intent; marker not sent");
                                link.upload(path,data);
                            }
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
                        if(link.healthy){String rl=link.unlockRecLimit();if(rl!=null)append(rl);}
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
                    append("No mod files uploaded. Full cold-reset the same camera: power OFF, remove battery, switch ON 5s, switch OFF, wait 10s, reinsert, power ON; reconnect and confirm the checklist. Permit is single-use and valid only in this app session.");
                }else if(diagnosticOnly&&clean){
                    stage("USB diagnostic passed • installation locked",100);
                    append("No mod files uploaded. Pass a fresh temporary file readback to enable one experimental RAM install.");
                }else if(!diagnosticOnly&&clean&&SafeTransfer.receiptOk(receipt)){
                    getPreferences(MODE_PRIVATE).edit().putBoolean(PENDING,false).commit();
                    stage("Verified install receipt received",100);
                    append("Check MENU tab 7 manually. A full cold reset is required before another installation.");
                }else if(!diagnosticOnly&&getPreferences(MODE_PRIVATE).getBoolean(PENDING,false)&&clean){
                    nextReceipt=true;stage("Payload delivered • installation verification pending",100);
                    append("Disconnect USB after transfer stops; keep battery inserted. Let camera return to shooting mode and check MODS tab 7. Reconnect to finish receipt verification. Do not reinstall.");
                }else{
                    stage("Outcome unverified • recovery required",100);
                    append("Do not retry. Disconnect after transfer stops, power OFF, remove battery, switch ON 5s, switch OFF, wait 10s, reinsert and power ON. Confirm stock operation before another attempt.");
                }
            }catch(Exception e){stage("Stopped: "+e.getMessage(),0);append("Do not retry automatically. If camera is unresponsive, disconnect only after transfer has stopped, power OFF, remove battery, switch ON 5s, switch OFF, wait 10s, reinsert and power ON.");}
            finally{if(wake!=null&&wake.isHeld())wake.release();final boolean receiptNext=nextReceipt;runOnUiThread(()->{busy=false;safetyConfirmed=false;resetConfirmed=false;if(!live())return;refresh();if(receiptNext)waitForReceiptReconnect();});}
        },"camera-usb").start();
    }
    // Explicit receipt-only session. Never sends SET_FILE2, DELETE, or activation.
    void readReceiptOnly(){
        if(!sessionAcknowledged||safetyPageVisible||busy||!safetyConfirmed||!packOk)return;
        safetyConfirmed=false;resetConfirmed=false;
        if(!getPreferences(MODE_PRIVATE).edit().putBoolean(RECOVERY,true).commit()){status.setText("Cannot save recovery lock");return;}
        diagnosticPassed=false;busy=true;history.setLength(0);append("\n=== "+new java.util.Date()+" • RECEIPT ONLY ===");refreshButtons();
        wake=((PowerManager)getSystemService(POWER_SERVICE)).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK,"A7IIIMods:Receipt");wake.setReferenceCounted(false);wake.acquire(5*60*1000L);
        new Thread(()->{
            try{
                Pack p=Pack.load(getAssets());UsbDevice d=find(MASS);
                if(d==null)throw new IOException("Mass Storage camera not connected");
                stage("Requesting receipt-only USB permission",5);permission(d);
                try(Link entry=new Link(manager,d,true)){try{entry.start();entry.authenticate(p);}finally{entry.stop();}}
                UsbDevice svc=awaitService();permission(svc);
                byte[] receipt=null;boolean clean=true;
                try(Link link=new Link(manager,svc)){
                    link.receiptOnly=true;boolean mountAttempt=false;
                    try{
                        link.start();link.authenticate(p);stage("Reading existing camera receipt",50);
                        mountAttempt=true;link.command(0x4002,new byte[]{0,0});
                        link.path(SafeTransfer.PREFIX+"receipt");
                        receipt=link.command(0x4011,new byte[]{0,(byte)255,0});
                        append("Camera receipt: "+new String(receipt,StandardCharsets.UTF_8));
                    }finally{
                        if(mountAttempt&&link.healthy)try{link.command(0x4002,new byte[]{0,1});}catch(Exception e){clean=false;append("Receipt unmount not confirmed: "+e.getMessage());}
                        if(!link.healthy)clean=false;
                        append(link.stop()?"Service stop acknowledged":"Service stop not acknowledged; observing USB return");
                    }
                }
                boolean returned=awaitMassStorageReturn();append(returned?"USB return verified":"USB return not verified");
                if(clean&&returned&&SafeTransfer.receiptOk(receipt)){
                    getPreferences(MODE_PRIVATE).edit().putBoolean(PENDING,false).commit();
                    stage("Installation receipt verified • RAM mods installed",100);
                    append("Loader reports persistent state unchanged. Not an independent full-flash audit. Confirm MODS functionality manually; cold reset before another install.");
                }else{
                    stage("Receipt incomplete or USB cleanup unverified",100);
                    append("Do not reinstall. If responsive, inspect camera menu; if unresponsive, disconnect after operations stop and cold reset.");
                }
            }catch(Exception e){stage("Receipt verification stopped: "+e.getMessage(),0);append("No mod payload sent. Do not automatically retry.");}
            finally{if(wake!=null&&wake.isHeld())wake.release();runOnUiThread(()->{busy=false;safetyConfirmed=false;resetConfirmed=false;if(live())refresh();});}
        },"camera-receipt").start();
    }
    @Override public void onBackPressed(){
        if(busy){Toast.makeText(this,"Transfer in progress",Toast.LENGTH_SHORT).show();return;}
        if(safetyPageVisible&&sessionAcknowledged){returnToInstaller();return;}
        super.onBackPressed();
    }
    @Override protected void onDestroy(){ui.removeCallbacks(reconnectCheck);ui.removeCallbacks(reconnectTimeout);if(receiverRegistered)unregisterReceiver(receiver);super.onDestroy();}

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
            if(!(BuildConfig.CINEMA_PACK?"cinema":"stable").equals(prop.getProperty("variant")))throw new IOException("Wrong APK payload variant");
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
        final UsbDeviceConnection conn;final UsbInterface intf;final UsbEndpoint in,out;final int pid;int sequence=1;boolean healthy=true;boolean receiptOnly=false;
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
        static int ret(byte[] data){return UsbResponse.code(data);}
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
            if(receiptOnly&&code!=0x4002&&code!=0x400f&&code!=0x4011)throw new IOException("Receipt-only mode forbids this command");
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
            if(receiptOnly&&!p.equals(SafeTransfer.PREFIX+"receipt"))throw new IOException("Receipt-only path refused");
            if(!p.equals("/tmp/jiritsu/libJit.so")&&!p.matches("/tmp/jiritsu/lwprobe_[0-9a-f]{16}[.]bin")&&!p.matches("/tmp/jiritsu/\\.\\./\\.\\./tmp_bt/mlv2/(p[0-9]{3}|usb_ready|receipt)"))throw new IOException("Unexpected remote path");
            command(0x400f,join(new byte[]{0},join(p.getBytes(StandardCharsets.US_ASCII),new byte[]{0})));
        }
        void upload(String p,byte[] data)throws IOException{path(p);command(0x4010,join(new byte[]{0,(byte)255,0},data));}
        byte[] adjustControl(int cmd,byte[] body)throws IOException{
            if(pid!=SERVICE||!healthy)throw new IOException("Service mode required");
            byte[] packet=le(4+body.length).putShort((short)0x0603).putShort((short)cmd).put(body).array();
            write(le(12+packet.length).putInt(packet.length).putShort((short)0x40).putShort((short)sequence).putInt(0).put(packet).array());
            ByteArrayOutputStream received=new ByteArrayOutputStream();int response=0;
            while(true){
                ByteBuffer h=readLE(read(12));int size=h.getInt();h.getShort();int seq=h.getShort()&65535;h.get();h.get();h.get();response=h.get()&255;
                if(seq!=sequence||size<0||size>4*1024*1024)throw new IOException("Invalid Senser response header");
                int left=Math.min(size,0x100000);
                while(left>0){byte[] b=read(Math.min(left,0x8000));received.write(b,0,b.length);left-=b.length;}
                if(size<=0x100000)break;
            }
            sequence=(sequence+1)&65535;
            if(response!=0)throw new IOException("Senser adjust control error "+response);
            return received.toByteArray();
        }
        String unlockRecLimit(){
            try{
                boolean changed=false;
                byte[] b0=adjustControl(1,le(4).putInt(0x003c0373).array());
                byte[] b1=adjustControl(1,le(4).putInt(0x003c0374).array());
                byte[] b2=adjustControl(1,le(4).putInt(0x003c0375).array());
                if(b0.length==1&&b1.length==1&&b2.length==1&&(b0[0]&255)==0&&(b1[0]&255)==29&&(b2[0]&255)==50){
                    adjustControl(2,le(5).putInt(0x003c0373).put((byte)13).array());
                    adjustControl(2,le(5).putInt(0x003c0374).put((byte)1).array());
                    adjustControl(2,le(5).putInt(0x003c0375).put((byte)0).array());
                    changed=true;
                }
                byte[] b4k=adjustControl(1,le(4).putInt(0x003c04b6).array());
                if(b4k.length==2&&((b4k[0]&255)|((b4k[1]&255)<<8))<0x7fff){
                    adjustControl(2,le(6).putInt(0x003c04b6).putShort((short)0x7fff).array());
                    changed=true;
                }
                if(changed){
                    adjustControl(3,le(2).putShort((short)0).array());
                    return "30min recording limit permanently removed";
                }
                return null;
            }catch(Exception ex){
                return "Rec-limit check skipped: "+ex.getMessage();
            }
        }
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
