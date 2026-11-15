package com.pomegr.ui.callbacks;

import androidx.annotation.NonNull;

import com.pomegr.db.SitePermission;

public interface PermissionSiteItemCallback {
    void onDelete(@NonNull SitePermission item);
}
