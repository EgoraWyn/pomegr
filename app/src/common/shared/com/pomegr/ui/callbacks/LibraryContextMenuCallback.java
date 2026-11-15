package com.pomegr.ui.callbacks;

import com.pomegr.ui.widgets.menus.library.LibraryContextMenuWidget;

public interface LibraryContextMenuCallback {
    void onOpenInNewWindowClick(LibraryContextMenuWidget.LibraryContextMenuItem item);
    void onOpenInNewTabClick(LibraryContextMenuWidget.LibraryContextMenuItem item);
}
