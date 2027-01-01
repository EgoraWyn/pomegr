package com.pomegr.utils;

import android.app.ActivityManager;
import android.content.Context;
import android.content.Intent;
import android.os.Process;
import android.util.Log;

import androidx.annotation.NonNull;

import java.util.ArrayList;

public class SystemUtils {

    private static final String LOGTAG = SystemUtils.createLogtag(SystemUtils.class);

    public static final long ONE_DAY_MILLIS = 86400000;
    public static final long TWO_DAYS_MILLIS = 172800000;
    public static final long ONE_WEEK_MILLIS = 604800000;

    public static void restart(@NonNull Context context) {
        context.startActivity(
                Intent.makeRestartActivityTask(
                        context.getPackageManager().getLaunchIntentForPackage(
                                context.getPackageName()).getComponent()));
        Runtime.getRuntime().exit(0);
    }

    @NonNull
    public static String createLogtag(@NonNull Class aClass) {
        return "VRB[" + aClass.getSimpleName() + "]";
    }

    public static void clearCrashFiles(@NonNull Context context, final ArrayList<String> aFiles) {
        for (String file : aFiles) {
            Log.e(LOGTAG, "Deleting crash file: " + file);
            context.deleteFile(file);
        }
    }

    public static boolean isMainProcess(@NonNull Context context) {
        int pid = Process.myPid();

        final ActivityManager activityManager = (ActivityManager) context.getSystemService(Context.ACTIVITY_SERVICE);
        if (activityManager == null) {
            return false;
        }

        return activityManager.getRunningAppProcesses().stream().anyMatch(processInfo ->
                processInfo.pid == pid && processInfo.processName.equals(context.getPackageName()));
    }

}
