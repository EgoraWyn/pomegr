package com.igalia.wolvic.ui.widgets.menus;

import android.content.Context;
import android.content.res.Configuration;
import android.net.Uri;
import android.view.View;

import androidx.annotation.IntDef;
import androidx.annotation.Nullable;

import com.igalia.wolvic.R;
import com.igalia.wolvic.ui.widgets.UIWidget;
import com.igalia.wolvic.ui.widgets.WidgetPlacement;
import com.igalia.wolvic.utils.ViewUtils;

import java.util.ArrayList;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.stream.IntStream;

public class VideoProjectionMenuWidget extends MenuWidget {

    @IntDef(value = { VIDEO_PROJECTION_NONE, VIDEO_PROJECTION_3D_SIDE_BY_SIDE, VIDEO_PROJECTION_360,
                      VIDEO_PROJECTION_360_STEREO, VIDEO_PROJECTION_180,
                      VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT, VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM,
                      VIDEO_PROJECTION_3D_TOP_BOTTOM, VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT, VIDEO_PROJECTION_FLAT })
    public @interface VideoProjectionFlags {}

    public static final int VIDEO_PROJECTION_NONE = -1;
    public static final int VIDEO_PROJECTION_3D_SIDE_BY_SIDE = 0;
    public static final int VIDEO_PROJECTION_360 = 1;
    public static final int VIDEO_PROJECTION_360_STEREO = 2;
    public static final int VIDEO_PROJECTION_180 = 3;
    public static final int VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT = 4;
    public static final int VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM = 5;
    public static final int VIDEO_PROJECTION_3D_TOP_BOTTOM = 6;
    public static final int VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT = 7;
    // questvr: 2D video on a free-movable (grip) and zoomable (thumbstick) screen
    public static final int VIDEO_PROJECTION_FLAT = 8;
    // questvr: menu actions (not projections)
    public static final int VIDEO_ACTION_TOGGLE_STATIC = 100;
    public static final int VIDEO_ACTION_RESET_PLACEMENT = 101;

    public interface Delegate {
        void onVideoProjectionClick(@VideoProjectionFlags int aProjection);
    }

    class ProjectionMenuItem extends MenuItem {
        @VideoProjectionFlags int projection;
        public ProjectionMenuItem(@VideoProjectionFlags int aProjection, String aString, int aImage) {
            super(aString, aImage, () -> handleClick(aProjection));
            projection = aProjection;
        }
    }

    ArrayList<MenuItem> mItems;
    Delegate mDelegate;
    @VideoProjectionFlags int mSelectedProjection = VIDEO_PROJECTION_3D_SIDE_BY_SIDE;

    public VideoProjectionMenuWidget(Context aContext) {
        super(aContext, R.layout.menu);

        updateUI();
    }

    @Override
    protected void initializeWidgetPlacement(WidgetPlacement aPlacement) {
        aPlacement.visible = false;
        aPlacement.width =  WidgetPlacement.dpDimension(getContext(), R.dimen.video_projection_menu_width);
        aPlacement.parentAnchorX = 0.5f;
        aPlacement.parentAnchorY = 1.0f;
        aPlacement.anchorX = 0.0f;
        aPlacement.anchorY = 0.0f;
        aPlacement.translationY = WidgetPlacement.dpDimension(getContext(), R.dimen.video_projection_menu_translation_y);
        aPlacement.translationZ = 2.0f;
    }

    @Override
    public void updateUI() {
        super.updateUI();

        createMenuItems();
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);

        updateUI();
    }

    public void setParentWidget(UIWidget aParent) {
        mWidgetPlacement.parentHandle = aParent.getHandle();
    }

    public void setDelegate(@Nullable Delegate aDelegate) {
        mDelegate = aDelegate;
    }

    private void createMenuItems() {
        mItems = new ArrayList<>();

        // questvr: "2D" is the movable/zoomable screen; there is no separate locked 2D mode any more
        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_FLAT, getContext().getString(R.string.video_mode_2d),
                R.drawable.ic_icon_videoplayback_2d));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_3D_SIDE_BY_SIDE, getContext().getString(R.string.video_mode_3d_side),
                R.drawable.ic_icon_videoplayback_3dsidebyside));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_3D_TOP_BOTTOM, getContext().getString(R.string.video_mode_3d_top_bottom),
                R.drawable.ic_icon_videoplayback_3dtopbottom));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_360, getContext().getString(R.string.video_mode_360),
                R.drawable.ic_icon_videoplayback_360));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT, getContext().getString(R.string.video_mode_360_stereo_leftright),
                R.drawable.ic_icon_videoplayback_360_stereo_leftright));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_360_STEREO, getContext().getString(R.string.video_mode_360_stereo),
                R.drawable.ic_icon_videoplayback_360_stereo));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_180, getContext().getString(R.string.video_mode_180),
                R.drawable.ic_icon_videoplayback_180));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT, getContext().getString(R.string.video_mode_180_left_right),
                R.drawable.ic_icon_videoplayback_180_stereo_leftright));

        mItems.add(new ProjectionMenuItem(VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM, getContext().getString(R.string.video_mode_180_top_bottom),
                R.drawable.ic_icon_videoplayback_180_stereo_topbottom));


        super.updateMenuItems(mItems);

        mWidgetPlacement.height = mItems.size() * WidgetPlacement.dpDimension(getContext(), R.dimen.menu_item_height);
        mWidgetPlacement.height += mBorderWidth * 2;
    }

    private void handleAction(int aAction) {
        if (mDelegate != null) {
            mDelegate.onVideoProjectionClick(aAction);
        }
    }

    private void handleClick(@VideoProjectionFlags int aVideoProjection) {
        mSelectedProjection = aVideoProjection;
        if (mDelegate != null) {
            mDelegate.onVideoProjectionClick(aVideoProjection);
        }
    }

    public @VideoProjectionFlags int getSelectedProjection() {
        return mSelectedProjection;
    }

    public void setSelectedProjection(@VideoProjectionFlags int aProjection) {
        mSelectedProjection = aProjection;
        int index = IntStream.range(0, mItems.size())
                .filter(i -> mItems.get(i) instanceof ProjectionMenuItem && ((ProjectionMenuItem)mItems.get(i)).projection == aProjection)
                .findFirst()
                .orElse(-1);
        setSelectedItem(index);
    }

    /**
     * questvr: best guess of the projection from the page URL and title. VR sites label their videos
     * ("VR180", "360", "SBS", ...); anything unlabelled is a normal 2D video.
     */
    public static @VideoProjectionFlags int guessProjection(String aURL, String aTitle) {
        final String text = ((aURL != null ? aURL : "") + " " + (aTitle != null ? aTitle : "")).toLowerCase();
        final boolean topBottom = text.matches(".*(\\btb\\b|top[ _-]?bottom|over[ _-]?under|\\bou\\b).*");
        final boolean stereo = topBottom || text.matches(".*(\\bsbs\\b|side[ _-]?by[ _-]?side|\\b3d\\b|stereo|\\blr\\b).*");
        if (text.matches(".*(\\b360\\b|360°|360vr|vr360).*")) {
            if (!stereo) return VIDEO_PROJECTION_360;
            return topBottom ? VIDEO_PROJECTION_360_STEREO : VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT;
        }
        if (text.matches(".*(\\b180\\b|180°|vr180|180vr|\\bvr\\b|virtual reality).*")) {
            // Nearly all VR180 video is stereo side-by-side.
            return topBottom ? VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM : VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT;
        }
        if (stereo) {
            return topBottom ? VIDEO_PROJECTION_3D_TOP_BOTTOM : VIDEO_PROJECTION_3D_SIDE_BY_SIDE;
        }
        return VIDEO_PROJECTION_FLAT;
    }

    public static @VideoProjectionFlags int getAutomaticProjection(String aURL, AtomicBoolean autoEnter) {
        if (aURL == null) {
            return VIDEO_PROJECTION_NONE;
        }

        Uri uri = Uri.parse(aURL);
        if (uri == null || uri.isOpaque()) {
            return VIDEO_PROJECTION_NONE;
        }

        String projection = uri.getQueryParameter("mozVideoProjection");
        if (projection == null) {
            projection = uri.getQueryParameter("mozvideoprojection");
            if (projection == null) {
                return VIDEO_PROJECTION_NONE;
            }
        }
        projection = projection.toLowerCase();

        autoEnter.set(projection.endsWith("_auto"));

        if (projection.startsWith("360lr")) {
            return VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT;
        } else if (projection.startsWith("360tb") || projection.startsWith("360s")) {
            return VIDEO_PROJECTION_360_STEREO;
        } else if (projection.startsWith("360")) {
            return VIDEO_PROJECTION_360;
        } else if (projection.startsWith("180lr")) {
            return VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT;
        } else if (projection.startsWith("180tb")) {
            return VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM;
        } else if (projection.startsWith("180")) {
            return VIDEO_PROJECTION_180;
        } else if (projection.startsWith("3dtb")) {
            return VIDEO_PROJECTION_3D_TOP_BOTTOM;
        } else if (projection.startsWith("3d")) {
            return VIDEO_PROJECTION_3D_SIDE_BY_SIDE;
        }

        return VIDEO_PROJECTION_NONE;
    }

    @Override
    public void onGlobalFocusChanged(View oldFocus, View newFocus) {
        if (!ViewUtils.isEqualOrChildrenOf(this, newFocus) && isVisible()) {
            hide(KEEP_WIDGET);
        }
    }

}
