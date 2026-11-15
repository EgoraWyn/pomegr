package com.pomegr.ui.callbacks;

import android.view.View;

import com.pomegr.ui.adapters.SystemNotification;

public interface SystemNotificationItemCallback {
    void onClick(View view, SystemNotification item);
    void onDelete(View view, SystemNotification item);
}
