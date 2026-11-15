package com.pomegr.ui.callbacks;

import com.pomegr.ui.widgets.menus.library.HistoryContextMenuWidget;

public interface HistoryContextMenuCallback extends LibraryContextMenuCallback {
    void onAddToBookmarks(HistoryContextMenuWidget.LibraryContextMenuItem item);
    void onRemoveFromBookmarks(HistoryContextMenuWidget.LibraryContextMenuItem item);
}
