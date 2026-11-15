package com.pomegr.browser.api;

import com.pomegr.browser.api.impl.SessionStateImpl;

/*
 * Interface representing a saved session state.
 */
public interface WSessionState {
    boolean isEmpty();
    String toJson();
    String getCurrentUri();

    static WSessionState fromJson(String json) {
        return SessionStateImpl.fromJson(json);
    }
}
