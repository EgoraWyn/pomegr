package com.igalia.wolvic.browser.api.impl;

import android.util.Log;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

import com.igalia.wolvic.browser.api.WSession;
import com.igalia.wolvic.utils.SystemUtils;

import org.json.JSONException;
import org.json.JSONObject;
import org.mozilla.geckoview.GeckoRuntime;
import org.mozilla.geckoview.WebExtension;

import java.util.HashMap;
import java.util.Map;

/**
 * questvr: two-way bridge between the VR video player and the page's &lt;video&gt; element.
 *
 * Most sites never use the Media Session API, so the player's timeline and seek/play/pause did
 * nothing on them. The built-in video_bridge extension runs in every frame, reports the state of
 * the active video and executes commands. The frame that reported most recently is the one
 * commanded, which follows the video the user is actually watching.
 */
class VideoBridgeController {
    private static final String LOGTAG = SystemUtils.createLogtag(VideoBridgeController.class);

    private static final String EXTENSION_ID = "video-bridge@questvr";
    private static final String EXTENSION_URL = "resource://android/assets/extensions/video_bridge/";
    private static final String NATIVE_APP = "videoBridge";

    private static class SessionState {
        @Nullable WebExtension.Port activePort;
        double activeDuration = -1;
        int width;
        int height;
        @Nullable WSession.VideoBridgeDelegate delegate;
    }

    private final Map<SessionImpl, SessionState> mSessions = new HashMap<>();
    private @Nullable WebExtension mExtension;

    VideoBridgeController(@NonNull GeckoRuntime runtime) {
        runtime.getWebExtensionController().ensureBuiltIn(EXTENSION_URL, EXTENSION_ID).accept(extension -> {
            mExtension = extension;
            for (SessionImpl session : mSessions.keySet()) {
                setMessageDelegate(session);
            }
        }, throwable -> Log.e(LOGTAG, "Unable to install the video bridge extension: " + throwable));
    }

    void attach(@NonNull SessionImpl session) {
        mSessions.put(session, new SessionState());
        if (mExtension != null) {
            setMessageDelegate(session);
        }
    }

    void detach(@NonNull SessionImpl session) {
        if (mSessions.remove(session) == null) {
            return;
        }
        if (mExtension != null) {
            session.getGeckoSession().getWebExtensionController().setMessageDelegate(mExtension, null, NATIVE_APP);
        }
    }

    void setDelegate(@NonNull SessionImpl session, @Nullable WSession.VideoBridgeDelegate delegate) {
        SessionState state = mSessions.get(session);
        if (state != null) {
            state.delegate = delegate;
        }
    }

    boolean isConnected(@NonNull SessionImpl session) {
        SessionState state = mSessions.get(session);
        return state != null && state.activePort != null;
    }

    boolean send(@NonNull SessionImpl session, @NonNull JSONObject command) {
        SessionState state = mSessions.get(session);
        if (state == null || state.activePort == null) {
            return false;
        }
        state.activePort.postMessage(command);
        return true;
    }

    private void setMessageDelegate(@NonNull SessionImpl session) {
        session.getGeckoSession().getWebExtensionController().setMessageDelegate(mExtension, new WebExtension.MessageDelegate() {
            @Override
            public void onConnect(@NonNull WebExtension.Port port) {
                SessionState state = mSessions.get(session);
                if (state == null) {
                    port.disconnect();
                    return;
                }
                Log.d(LOGTAG, "video bridge connected: " + port.sender.url);
                port.setDelegate(new WebExtension.PortDelegate() {
                    @Override
                    public void onPortMessage(@NonNull Object message, @NonNull WebExtension.Port from) {
                        if (!(message instanceof JSONObject)) {
                            return;
                        }
                        JSONObject json = (JSONObject) message;
                        if (!"state".equals(json.optString("type"))) {
                            return;
                        }
                        // A playing video always wins; a paused one only takes over when nothing
                        // else is connected, so ads or previews in other frames don't steal control.
                        boolean paused = json.optBoolean("paused", true);
                        // Another frame only takes over with a longer video (short clips are previews/ads).
                        double duration = json.optDouble("d", -1);
                        if (state.activePort == null || state.activePort == from ||
                                (!paused && duration > state.activeDuration)) {
                            state.activePort = from;
                            state.activeDuration = duration;
                        } else {
                            return;
                        }
                        int width = json.optInt("w", 0);
                        int height = json.optInt("h", 0);
                        if (state.delegate != null && width > 0 && height > 0 &&
                                (width != state.width || height != state.height)) {
                            state.width = width;
                            state.height = height;
                            state.delegate.onVideoSize(width, height);
                        }
                        if (state.delegate != null) {
                            state.delegate.onVideoState(
                                    json.optDouble("t", 0),
                                    json.optDouble("d", -1),
                                    paused,
                                    json.optBoolean("ended", false),
                                    json.optDouble("rate", 1),
                                    json.optDouble("volume", 1),
                                    json.optBoolean("muted", false));
                        }
                    }

                    @Override
                    public void onDisconnect(@NonNull WebExtension.Port disconnected) {
                        if (state.activePort == disconnected) {
                            state.activePort = null;
                            state.activeDuration = -1;
                            state.width = 0;
                            state.height = 0;
                        }
                    }
                });
            }
        }, NATIVE_APP);
    }

    static JSONObject command(@NonNull String cmd, @Nullable String key, @Nullable Object value) {
        JSONObject json = new JSONObject();
        try {
            json.put("cmd", cmd);
            if (key != null) {
                json.put(key, value);
            }
        } catch (JSONException e) {
            Log.e(LOGTAG, "Unable to build video bridge command: " + e);
        }
        return json;
    }
}
