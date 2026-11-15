package com.pomegr.ui.widgets;

import com.pomegr.AppExecutors;
import com.pomegr.browser.Accounts;
import com.pomegr.browser.Addons;
import com.pomegr.browser.LoginStorage;
import com.pomegr.browser.Places;
import com.pomegr.browser.Services;
import com.pomegr.browser.engine.SessionStore;
import com.pomegr.db.AppDatabase;
import com.pomegr.db.DataRepository;
import com.pomegr.downloads.DownloadsManager;
import com.pomegr.speech.SpeechRecognizer;
import com.pomegr.utils.BitmapCache;
import com.pomegr.utils.ConnectivityReceiver;
import com.pomegr.utils.EnvironmentsManager;
import com.pomegr.utils.DictionariesManager;

public interface AppServicesProvider {

    SessionStore getSessionStore();
    Services getServices();
    Places getPlaces();
    AppDatabase getDatabase();
    AppExecutors getExecutors();
    DataRepository getRepository();
    BitmapCache getBitmapCache();
    Accounts getAccounts();
    DownloadsManager getDownloadsManager();
    SpeechRecognizer getSpeechRecognizer();
    EnvironmentsManager getEnvironmentsManager();
    DictionariesManager getDictionariesManager();
    LoginStorage getLoginStorage();
    Addons getAddons();
    ConnectivityReceiver getConnectivityReceiver();
}
