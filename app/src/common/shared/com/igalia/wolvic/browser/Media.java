package com.igalia.wolvic.browser;

import androidx.annotation.NonNull;
import androidx.annotation.Nullable;

import com.igalia.wolvic.browser.api.WMediaSession;
import com.igalia.wolvic.browser.api.WSession;
import com.igalia.wolvic.utils.SystemUtils;

import java.util.concurrent.CopyOnWriteArrayList;

public class Media implements WMediaSession.Delegate, WSession.VideoBridgeDelegate {
    private static final String LOGTAG = SystemUtils.createLogtag(Media.class);
    private boolean mIsFullscreen = false;
    private @Nullable
    WMediaSession mMediaSession;
    private double mCurrentTime  = 0.0f;
    private @Nullable WMediaSession.Metadata mMetaData;
    private @Nullable WMediaSession.ElementMetadata mElement;
    private double mPlaybackRate = 1.0f;
    private double mDuration = -1.0f;
    private boolean mPlaying = false;
    private boolean mEnded = false;
    private double mVolume = 1.0f;
    private boolean mIsMuted = false;
    private CopyOnWriteArrayList<WMediaSession.Delegate> mMediaListeners;
    private ResizeDelegate mResizeDelegate;
    private VideoAvailabilityListener mAvailabilityDelegate;
    private long mFeatures = 0;
    // questvr: direct <video> control through the video bridge extension, used when available
    private @Nullable WSession mBridgeSession;
    private boolean mBridgeConnected = false;
    private @Nullable WSession mLastSession;

    public Media() {
        mMediaListeners = new CopyOnWriteArrayList<>();
    }

    public void addMediaListener(WMediaSession.Delegate aListener) {
        mMediaListeners.add(aListener);
    }

    public void removeMediaListener(WMediaSession.Delegate aListener) {
        mMediaListeners.remove(aListener);
    }

    public boolean isActive() {
        return mMediaSession != null && mMediaSession.isActive();
    }

    public double getDuration() {
        return mDuration;
    }

    public boolean isFullscreen() {
        return mIsFullscreen;
    }

    public boolean canPlay() {
        return useBridge() || (mFeatures & WMediaSession.Feature.PLAY) != 0;
    }

    public boolean canPause() {
        return useBridge() || (mFeatures & WMediaSession.Feature.PAUSE) != 0;
    }

    public boolean canSeek() {
        return useBridge() || (mFeatures & WMediaSession.Feature.SEEK_TO) != 0;
    }

    public boolean canSkipAd() {  return (mFeatures & WMediaSession.Feature.SKIP_AD) != 0; };

    public double getCurrentTime() {
        return mCurrentTime;
    }

    public WMediaSession.Metadata getMetaData() {
        return mMetaData;
    }

    public double getPlaybackRate() {
        return mPlaybackRate;
    }

    public boolean isPlaying() {
        return mPlaying;
    }

    public boolean isEnded() {
        return mEnded;
    }

    public double getVolume() {
        return mVolume;
    }

    public boolean isMuted() {
        return mIsMuted;
    }

    public void setBridgeSession(@Nullable WSession aSession) {
        mBridgeSession = aSession;
        mBridgeConnected = false;
        mBridgeWidth = 0;
        mBridgeHeight = 0;
    }

    public boolean isBridgeConnected() {
        return mBridgeSession != null && mBridgeConnected;
    }

    private boolean useBridge() {
        return mBridgeSession != null && mBridgeConnected;
    }

    public void seek(double aTime) {
       if (useBridge() && mBridgeSession.videoBridgeSeek(aTime)) {
           mCurrentTime = aTime;
           return;
       }
       if (mMediaSession != null) {
           mMediaSession.seekTo(aTime, true);
       }
    }

    public void seekForward() {
        if (useBridge()) {
            seek(mDuration > 0 ? Math.min(mDuration, mCurrentTime + 10) : mCurrentTime + 10);
            return;
        }
        if (mMediaSession != null) {
            mMediaSession.seekForward();
        }
    }

    public void seekBackward() {
        if (useBridge()) {
            seek(Math.max(0, mCurrentTime - 10));
            return;
        }
        if (mMediaSession != null) {
            mMediaSession.seekBackward();
        }
    }

    public void play() {
        if (useBridge() && mBridgeSession.videoBridgePlay()) {
            return;
        }
        if (mMediaSession != null) {
            mMediaSession.play();
        }
    }

    public void pause() {
        if (useBridge() && mBridgeSession.videoBridgePause()) {
            return;
        }
        if (mMediaSession != null) {
            mMediaSession.pause();
        }
    }

    public void setVolume(double aVolume) {
        if (useBridge() && mBridgeSession.videoBridgeSetVolume(aVolume)) {
            mVolume = aVolume;
        }
    }

    public boolean canCtrlVolume() {
        return useBridge() || (mMediaSession != null && mMediaSession.canCtrlVolume());
    }

    public void setMuted(boolean aIsMuted) {
        if (useBridge() && mBridgeSession.videoBridgeSetMuted(aIsMuted)) {
            mIsMuted = aIsMuted;
            return;
        }
        if (mMediaSession != null) {
            mMediaSession.muteAudio(aIsMuted);
            mIsMuted = aIsMuted;
        }
    }

    // questvr: the VR player sizes its texture to the video's own pixels. Gecko only reports them
    // for Media Session fullscreen; the video bridge knows them for every site.
    private static final int MAX_VIDEO_TEXTURE = 4096;
    private int mBridgeWidth = 0;
    private int mBridgeHeight = 0;

    public long getWidth() {
        if (mBridgeWidth > 0) return mBridgeWidth;
        return mElement != null ? mElement.width : 0;
    }

    public long getHeight() {
        if (mBridgeHeight > 0) return mBridgeHeight;
        return mElement != null ? mElement.height : 0;
    }

    @Override
    public void onVideoSize(int width, int height) {
        if (width > MAX_VIDEO_TEXTURE || height > MAX_VIDEO_TEXTURE) {
            final float scale = Math.min(MAX_VIDEO_TEXTURE / (float) width, MAX_VIDEO_TEXTURE / (float) height);
            width = Math.round(width * scale);
            height = Math.round(height * scale);
        }
        if (width == mBridgeWidth && height == mBridgeHeight) {
            return;
        }
        mBridgeWidth = width;
        mBridgeHeight = height;
        if (mResizeDelegate != null) {
            mResizeDelegate.onResize(width, height);
        }
    }

    public void skipAd() {
        if (canSkipAd() && mMediaSession != null) {
            mMediaSession.skipAd();
        }
    }

    // MediaSession

    // questvr: VideoBridgeDelegate. Feeds the same listeners as the Media Session callbacks.
    @Override
    public void onVideoState(double position, double duration, boolean paused, boolean ended,
                             double playbackRate, double volume, boolean muted) {
        mBridgeConnected = true;
        final boolean wasPlaying = mPlaying;
        mCurrentTime = position;
        if (duration > 0) {
            mDuration = duration;
        }
        mPlaying = !paused;
        mEnded = ended;
        mPlaybackRate = playbackRate;
        mVolume = volume;
        mIsMuted = muted;
        final WSession session = mLastSession != null ? mLastSession : mBridgeSession;
        final WMediaSession.PositionState state =
                new WMediaSession.PositionState(mDuration, mCurrentTime, mPlaybackRate);
        mMediaListeners.forEach(listener -> {
            listener.onPositionState(session, mMediaSession, state);
            if (wasPlaying != mPlaying) {
                if (mPlaying) {
                    listener.onPlay(session, mMediaSession);
                } else {
                    listener.onPause(session, mMediaSession);
                }
            }
        });
    }

    @Override
    public void onActivated(@NonNull WSession session, @NonNull WMediaSession mediaSession) {
        mLastSession = session;
        mMediaSession = mediaSession;
        mMediaListeners.forEach(listener -> listener.onActivated(session, mediaSession));
        if (mAvailabilityDelegate != null) {
            mAvailabilityDelegate.onVideoAvailabilityChanged(this, true);
        }
    }

    @Override
    public void onDeactivated(@NonNull WSession session, @NonNull WMediaSession mediaSession) {
        if (mMediaSession == mediaSession) {
            mMediaSession = null;
        }
        mMediaListeners.forEach(listener -> listener.onDeactivated(session, mediaSession));
        if (mAvailabilityDelegate != null) {
            mAvailabilityDelegate.onVideoAvailabilityChanged(this, false);
        }
    }

    @Override
    public void onMetadata(@NonNull WSession session, @NonNull WMediaSession mediaSession, @NonNull WMediaSession.Metadata meta) {
        if (mMediaSession == mediaSession) {
            mMetaData = meta;
        }
        mMediaListeners.forEach(listener -> listener.onMetadata(session, mediaSession, meta));
    }

    @Override
    public void onFeatures(@NonNull WSession session, @NonNull WMediaSession mediaSession, long features) {
        mFeatures = features;
        mMediaListeners.forEach(listener -> listener.onFeatures(session, mediaSession, features));
        if (canSkipAd()) {
            skipAd();
        }
    }

    @Override
    public void onPlay(@NonNull WSession session, @NonNull WMediaSession mediaSession) {
        mPlaying = true;
        mMediaListeners.forEach(listener -> listener.onPlay(session, mediaSession));
    }

    @Override
    public void onPause(@NonNull WSession session, @NonNull WMediaSession mediaSession) {
        mPlaying = false;
        mMediaListeners.forEach(listener -> listener.onPause(session, mediaSession));
    }

    @Override
    public void onStop(@NonNull WSession session, @NonNull WMediaSession mediaSession) {
        mPlaying = false;
        mMediaListeners.forEach(listener -> listener.onStop(session, mediaSession));
    }

    @Override
    public void onPositionState(@NonNull WSession session, @NonNull WMediaSession mediaSession, @NonNull WMediaSession.PositionState state) {
        if (mBridgeConnected) {
            // questvr: the video bridge reports the real element; page/helper Media Session
            // positions arriving in between made the timeline jump back and forth.
            return;
        }
        mCurrentTime = state.position;
        mPlaybackRate = state.playbackRate;
        mDuration = state.duration;
        mEnded = state.position >= state.duration;
        mMediaListeners.forEach(listener -> listener.onPositionState(session, mediaSession, state));
    }

    @Override
    public void onFullscreen(@NonNull WSession session, @NonNull WMediaSession mediaSession, boolean enabled, @Nullable WMediaSession.ElementMetadata meta) {
        long oldWidth = getWidth();
        long oldHeight = getHeight();
        mIsFullscreen = enabled;
        if (meta != null) {
            mElement = meta;
            mDuration = meta.duration;
        }
        if (mResizeDelegate!= null && meta != null) {
            final long w = getWidth();
            final long h = getHeight();
            if (w > 0 && h > 0 && w != oldWidth || h != oldHeight) {
                mResizeDelegate.onResize((int)w, (int)h);
            }
        }
        mMediaListeners.forEach(listener -> listener.onFullscreen(session, mediaSession, enabled, meta));
    }

    public interface ResizeDelegate {
        void onResize(int width, int height);
    }

    public void setResizeDelegate(ResizeDelegate aResizeDelegate) {
        mResizeDelegate = aResizeDelegate;
    }

    public void setAvailabilityDelegate(VideoAvailabilityListener aDelegate) {
        mAvailabilityDelegate = aDelegate;
    }
}
