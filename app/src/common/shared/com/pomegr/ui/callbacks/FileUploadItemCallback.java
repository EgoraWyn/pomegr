package com.pomegr.ui.callbacks;

import android.view.View;

import androidx.annotation.NonNull;

import com.pomegr.ui.adapters.FileUploadItem;

public interface FileUploadItemCallback {
    void onClick(@NonNull View view, @NonNull FileUploadItem item);
}
