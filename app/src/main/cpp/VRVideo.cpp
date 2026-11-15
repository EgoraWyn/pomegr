/* -*- Mode: C++; tab-width: 20; indent-tabs-mode: nil; c-basic-offset: 2 -*-
 * This Source Code Form is subject to the terms of the Mozilla Public
 * License, v. 2.0. If a copy of the MPL was not distributed with this
 * file, You can obtain one at http://mozilla.org/MPL/2.0/. */

#include "VRVideo.h"
#include <algorithm>
#include "DeviceDelegate.h"
#include "VRLayer.h"
#include "VRLayerNode.h"
#include "vrb/ConcreteClass.h"
#include "vrb/Color.h"
#include "vrb/CreationContext.h"
#include "vrb/Geometry.h"
#include "vrb/Matrix.h"
#include "vrb/Logger.h"
#include "vrb/ModelLoaderAndroid.h"
#include "vrb/Program.h"
#include "vrb/ProgramFactory.h"
#include "vrb/RenderState.h"
#include "vrb/RenderContext.h"
#include "vrb/TextureGL.h"
#include "vrb/TextureSurface.h"
#include "vrb/Toggle.h"
#include "vrb/Transform.h"
#include "vrb/VertexArray.h"

#include "Quad.h"
#include "Widget.h"

namespace crow {

struct VRVideo::State {
  vrb::CreationContextWeak context;
  std::weak_ptr<DeviceDelegate> deviceWeak;
  WidgetPtr window;
  VRVideoProjection projection;
  vrb::TransformPtr root;
  vrb::TogglePtr leftEye;
  vrb::TogglePtr rightEye;
  VRLayerPtr layer;
  device::EyeRect layerTextureBackup[2];
  bool mUseSameLayerForBothEyesBackup;
  float mWorldWidthBackup;
  float mWorlHeightBackup;
  // questvr placement
  vrb::Matrix reorient = vrb::Matrix::Identity();
  vrb::Matrix offset = vrb::Matrix::Identity();
  float zoom = 1.0f;
  bool grabbing = false;
  vrb::Matrix grabStartRotation = vrb::Matrix::Identity();
  vrb::Matrix grabStartOffset = vrb::Matrix::Identity();
  vrb::Vector grabPivot;
  // Cylinder (curved) window layers take their orientation from VRLayerCylinder::GetRotation(),
  // not from the scene graph, so the grab rotation has to be applied there too.
  VRLayerCylinderPtr cylinderLayer;
  vrb::Matrix cylinderRotationBackup = vrb::Matrix::Identity();
  bool headLocked = false;
  vrb::Matrix headLockRelative = vrb::Matrix::Identity(); // screen root relative to the head
  State()
    : mWorldWidthBackup(0)
    , mWorlHeightBackup(0)
    , mUseSameLayerForBothEyesBackup(true)
  {
  }

  void Initialize(const WidgetPtr& aWindow, const VRVideoProjection aProjection) {
    vrb::CreationContextPtr create = context.lock();
    window = aWindow;
    projection = aProjection;
    root = vrb::Transform::Create(create);

    window->SetTextureAspectMode(getAspectModeForProjection(aWindow, projection));

    VRLayerSurfacePtr windowLayer = aWindow->GetLayer();
    if (windowLayer) {
      layerTextureBackup[0] = windowLayer->GetTextureRect(device::Eye::Left);
      layerTextureBackup[1] = windowLayer->GetTextureRect(device::Eye::Right);
      mWorldWidthBackup = windowLayer->GetWorldWidth();
      mWorlHeightBackup = windowLayer->GetWorldHeight();

      updateProjectionLayer();
    } else {
      updateProjection();
    }
    root->AddNode(leftEye);
    if (rightEye) {
      root->AddNode(rightEye);
    }
  }

  static vrb::Matrix rotationOnly(const vrb::Matrix& aMatrix) {
    return aMatrix.Translate(-aMatrix.GetTranslation());
  }

  bool isQuadProjection() const {
    return projection == VRVideoProjection::VIDEO_PROJECTION_3D_SIDE_BY_SIDE ||
           projection == VRVideoProjection::VIDEO_PROJECTION_3D_TOP_BOTTOM ||
           projection == VRVideoProjection::VIDEO_PROJECTION_FLAT;
  }

  bool isEquirectLayer() const {
    return std::dynamic_pointer_cast<VRLayerEquirect>(layer) != nullptr;
  }

  void applyRoot() {
    if (root) {
      root->SetTransform(reorient.PostMultiply(offset));
    }
    if (cylinderLayer) {
      // World-space rotation the user applied: root = G * reorient  =>  G = reorient * offset * reorient^-1
      const vrb::Matrix world = reorient.PostMultiply(offset).PostMultiply(reorient.AfineInverse());
      cylinderLayer->SetRotation(rotationOnly(world).PostMultiply(cylinderRotationBackup));
    }
    // OpenXR equirect layers take their pose from the reorient pose, not the scene graph.
    if (auto equirect = std::dynamic_pointer_cast<VRLayerEquirect>(layer)) {
      equirect->SetPoseOffset(offset);
    }
  }

  void applyZoom() {
    if (auto equirect = std::dynamic_pointer_cast<VRLayerEquirect>(layer)) {
      equirect->SetZoom(zoom);
      return;
    }
    // Quad projections reuse the window layer: scale its world size around its own centre so the
    // screen grows/shrinks in place (scaling the transform would only push it away).
    if (!isQuadProjection()) {
      return;
    }
    VRLayerSurfacePtr windowLayer = window->GetLayer();
    if (windowLayer && mWorldWidthBackup > 0.0f) {
      windowLayer->SetWorldSize(mWorldWidthBackup * zoom, mWorlHeightBackup * zoom);
    }
  }

  // Minimum aspect ratio of a full side by side video. The value lies between
  // the widest half side by side frame of 21:9 (2.33) and two full 4:3 frames (2.67).
  static constexpr float kFullSideBySideMinAspect = 2.6f;

  // Maximum aspect ratio of a full top-bottom video. The value lies between
  // two stacked full 21:9 frames (1.17) and the narrowest half top-bottom frame of 4:3 (1.33).
  static constexpr float kFullTopBottomMaxAspect = 1.2f;

  static Widget::TextureAspectMode getAspectModeForProjection(const WidgetPtr& aWindow, const VRVideoProjection aProjection) {
    if (aProjection != VRVideoProjection::VIDEO_PROJECTION_3D_SIDE_BY_SIDE && aProjection != VRVideoProjection::VIDEO_PROJECTION_3D_TOP_BOTTOM) {
      return Widget::TextureAspectMode::None;
    }

    int32_t width, height;

    aWindow->GetSurfaceTextureSize(width, height);

    if (width <= 0 || height <= 0) {
      return Widget::TextureAspectMode::None;
    }

    const float aspect = (float)width / (float)height;

    if (aProjection == VRVideoProjection::VIDEO_PROJECTION_3D_SIDE_BY_SIDE && aspect >= kFullSideBySideMinAspect) {
      return Widget::TextureAspectMode::HalfWidth;
    }

    if (aProjection == VRVideoProjection::VIDEO_PROJECTION_3D_TOP_BOTTOM && aspect <= kFullTopBottomMaxAspect) {
      return Widget::TextureAspectMode::HalfHeight;
    }

    return Widget::TextureAspectMode::None;
  }

  void updateProjection() {
    switch (projection) {
      case VRVideoProjection::VIDEO_PROJECTION_3D_SIDE_BY_SIDE:
        leftEye = createQuadProjection(device::EyeRect(0.0f, 0.0f, 0.5f, 1.0f));
        rightEye = createQuadProjection(device::EyeRect(0.5f, 0.0f, 0.5f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_3D_TOP_BOTTOM:
        leftEye = createQuadProjection(device::EyeRect(0.0f, 0.0f, 1.0f, 0.5f));
        rightEye = createQuadProjection(device::EyeRect(0.0f, 0.5f, 1.0f, 0.5f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_FLAT:
        leftEye = createQuadProjection(device::EyeRect(0.0f, 0.0f, 1.0f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_360:
        leftEye = createSphereProjection(false, device::EyeRect(0.0f, 0.0f, 1.0f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_360_STEREO:
        leftEye = createSphereProjection(false, device::EyeRect(0.0f, 0.5f, 1.0f, 0.5f));
        rightEye = createSphereProjection(false, device::EyeRect(0.0f, 0.0f, 1.0f, 0.5f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT:
        leftEye = createSphereProjection(false, device::EyeRect(0.0f, 0.0f, 0.5f, 1.0f));
        rightEye = createSphereProjection(false, device::EyeRect(0.5f, 0.0f, 0.5f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_180:
        leftEye = createSphereProjection(true, device::EyeRect(0.0f, 0.0f, 1.0f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT:
        leftEye = createSphereProjection(true, device::EyeRect(0.0f, 0.0f, 0.5f, 1.0f));
        rightEye = createSphereProjection(true, device::EyeRect(0.5f, 0.0f, 0.5f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM:
        leftEye = createSphereProjection(true, device::EyeRect(0.0f, 0.5f, 1.0f, 0.5f));
        rightEye = createSphereProjection(true, device::EyeRect(0.0f, 0.0f, 1.0f, 0.5f));
        break;
    }
  }

  void updateProjectionLayer() {
    switch (projection) {
      case VRVideoProjection::VIDEO_PROJECTION_3D_SIDE_BY_SIDE:
        leftEye = createQuadProjectionLayer(device::EyeRect(0.0f, 0.0f, 0.5f, 1.0f), device::EyeRect(0.5f, 0.0f, 0.5f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_3D_TOP_BOTTOM:
        leftEye = createQuadProjectionLayer(device::EyeRect(0.0f, 0.0f, 1.0f, 0.5f), device::EyeRect(0.0f, 0.5f, 1.0f, 0.5f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_FLAT:
        leftEye = createQuadProjectionLayer(device::EyeRect(0.0f, 0.0f, 1.0f, 1.0f), device::EyeRect(0.0f, 0.0f, 1.0f, 1.0f));
        break;
      case VRVideoProjection::VIDEO_PROJECTION_360:
        create360ProjectionLayer();
        break;
      case VRVideoProjection::VIDEO_PROJECTION_360_STEREO:
        create360StereoProjectionLayer();
        break;
      case VRVideoProjection::VIDEO_PROJECTION_360_STEREO_LEFT_RIGHT:
        create360LRProjectionLayer();
        break;
      case VRVideoProjection::VIDEO_PROJECTION_180:
        create180ProjectionLayer();
        break;
      case VRVideoProjection::VIDEO_PROJECTION_180_STEREO_LEFT_RIGHT:
        create180LRProjectionLayer();
        break;
      case VRVideoProjection::VIDEO_PROJECTION_180_STEREO_TOP_BOTTOM:
        create180TBProjectionLayer();
        break;
    }
  }

  vrb::TogglePtr createSphereProjection(bool half, device::EyeRect aUVRect) {
    const int kCols = 70;
    const int kRows = 70;
    const float kRadius = 10.0f;

    vrb::CreationContextPtr create = context.lock();
    vrb::VertexArrayPtr array = vrb::VertexArray::Create(create);

    for (float row = 0; row <= kRows; row+= 1.0f) {
      const float alpha = row * (float)M_PI / kRows;
      const float sinAlpha = sinf(alpha);
      const float cosAlpha = cosf(alpha);

      for (float col = 0; col <= kCols; col++) {
        const float beta = col * (half ? 1.0f : 2.0f) * (float)M_PI / kCols;
        const float sinBeta = sinf(beta);
        const float cosBeta = cosf(beta);

        vrb::Vector vertex;
        vrb::Vector uv;
        vrb::Vector normal;
        normal.x() = cosBeta * sinAlpha;
        normal.y() = cosAlpha;
        normal.z() = sinBeta * sinAlpha;
        uv.x() = aUVRect.mX + (col / kCols) * aUVRect.mWidth;  // u
        uv.y() = aUVRect.mY + (row / kRows) * aUVRect.mHeight; // v
        vertex.x() = kRadius * normal.x();
        vertex.y() = kRadius * normal.y();
        vertex.z() = kRadius * normal.z();

        array->AppendVertex(vertex);
        array->AppendUV(uv);
        array->AppendNormal(vertex.Normalize());
      }
    }

    std::vector<int> indices;

    vrb::ProgramPtr program = create->GetProgramFactory()->CreateProgram(create, vrb::FeatureSurfaceTexture | vrb::FeatureHighPrecision);
    vrb::RenderStatePtr state = vrb::RenderState::Create(create);
    state->SetProgram(program);
    state->SetLightsEnabled(false);
    vrb::TexturePtr texture = std::dynamic_pointer_cast<vrb::Texture>(window->GetSurfaceTexture());
    state->SetTexture(texture);
    vrb::GeometryPtr geometry = vrb::Geometry::Create(create);
    geometry->SetVertexArray(array);
    geometry->SetRenderState(state);

    for (int row = 0; row < kRows; row++) {
      for (int col = 0; col < kCols; col++) {
        int first = 1 + (row * (kCols + 1)) + col;
        int second = first + kCols + 1;

        indices.clear();
        indices.push_back(first);
        indices.push_back(second);
        indices.push_back(first + 1);

        indices.push_back(second);
        indices.push_back(second + 1);
        indices.push_back(first + 1);
        geometry->AddFace(indices, indices, indices);
      }
    }

    vrb::TransformPtr transform = vrb::Transform::Create(create);
    if (half) {
      vrb::Matrix matrix = vrb::Matrix::Rotation(vrb::Vector(0.0f, 1.0f, 0.0f), (float) M_PI);
      transform->SetTransform(matrix);
    } else {
      transform->SetTransform(vrb::Matrix::Rotation(vrb::Vector(0.0f, 1.0f, 0.0f), (float) M_PI * -0.5f));
    }
    transform->AddNode(geometry);

    vrb::TogglePtr result = vrb::Toggle::Create(create);
    result->AddNode(transform);
    return result;
  }

  void create360ProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    leftEye = vrb::Toggle::Create(create);
    leftEye->AddNode(VRLayerNode::Create(create, equirect));
  }

  void create360StereoProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    vrb::Matrix leftTransform = vrb::Matrix::Identity();
    leftTransform.ScaleInPlace(vrb::Vector(1.0f, 0.5f, 1.0f));
    equirect->SetUVTransform(device::Eye::Left, leftTransform);

    vrb::Matrix rightTransform =  vrb::Matrix::Position(vrb::Vector(0.0f, 0.5f, 0.0f));
    rightTransform.ScaleInPlace(vrb::Vector(1.0f, 0.5f, 1.0f));
    equirect->SetUVTransform(device::Eye::Right, rightTransform);

    equirect->SetUseSameLayerForBothEyes(false);

    leftEye = vrb::Toggle::Create(create);
    leftEye->AddNode(VRLayerNode::Create(create, equirect));
    rightEye = vrb::Toggle::Create(create);
    rightEye->AddNode(VRLayerNode::Create(create, equirect));
  }

  void create360LRProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    vrb::Matrix leftTransform = vrb::Matrix::Identity();
    leftTransform.ScaleInPlace(vrb::Vector(0.5f, 1.0f, 1.0f));
    equirect->SetUVTransform(device::Eye::Left, leftTransform);

    vrb::Matrix rightTransform = vrb::Matrix::Position(vrb::Vector(0.5f, 0.0f, 0.0f));
    rightTransform.ScaleInPlace(vrb::Vector(0.5f, 1.0f, 1.0f));
    equirect->SetUVTransform(device::Eye::Right, rightTransform);

    equirect->SetUseSameLayerForBothEyes(false);

    leftEye = vrb::Toggle::Create(create);
    leftEye->AddNode(VRLayerNode::Create(create, equirect));
    rightEye = vrb::Toggle::Create(create);
    rightEye->AddNode(VRLayerNode::Create(create, equirect));
  }

  vrb::TogglePtr create180LayerToggle(const VRLayerEquirectPtr& aLayer) {
    vrb::CreationContextPtr create = context.lock();
    vrb::TogglePtr result = vrb::Toggle::Create(create);
    vrb::Matrix rotation = vrb::Matrix::Rotation(vrb::Vector(0.0f, 1.0f, 0.0f), -(float)M_PI * 0.5f);
    vrb::TransformPtr transform = vrb::Transform::Create(create);
    transform->AddNode(VRLayerNode::Create(create, aLayer));
    transform->SetTransform(rotation);
    result->AddNode(transform);
    return result;
  }

  void create180ProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    vrb::Matrix uvTransform = vrb::Matrix::Identity();
    uvTransform.ScaleInPlace(vrb::Vector(2.0f, 1.0f, 1.0f));
    uvTransform.TranslateInPlace(vrb::Vector(-0.5f, 0.0f, 0.0f));

    equirect->SetUVTransform(device::Eye::Left, uvTransform);
    equirect->SetUVTransform(device::Eye::Right, uvTransform);

    leftEye = create180LayerToggle(equirect);
  }

#ifdef OPENXR
  void create180LRProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    equirect->SetTextureRect(device::Eye::Left, device::EyeRect(0.0f, 0.0f, 0.5f, 1.0f));
    equirect->SetTextureRect(device::Eye::Right, device::EyeRect(0.5f, 0.0f, 0.5f, 1.0f));
    auto UVtransform = vrb::Matrix::Identity().Scale(vrb::Vector(2.0f, 1.0f, 1.0f)).Translate(vrb::Vector(-0.5, 0.0, 0.0));
    equirect->SetUVTransform(device::Eye::Left, UVtransform);
    equirect->SetUVTransform(device::Eye::Right, UVtransform);
    equirect->SetUseSameLayerForBothEyes(false);

    leftEye = create180LayerToggle(equirect);
  }
#else
  void create180LRProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    equirect->SetTextureRect(device::Eye::Left, device::EyeRect(0.0f, 0.0f, 0.5f, 1.0f));
    equirect->SetTextureRect(device::Eye::Right, device::EyeRect(0.5f, 0.0f, 0.5f, 1.0f));
    equirect->SetUVTransform(device::Eye::Right, vrb::Matrix::Position(vrb::Vector(0.5f, 0.0f, 0.0f)));

    leftEye = create180LayerToggle(equirect);
    rightEye = create180LayerToggle(equirect);
  }
#endif

  void create180TBProjectionLayer() {
    vrb::CreationContextPtr create = context.lock();
    DeviceDelegatePtr device = deviceWeak.lock();
    VRLayerEquirectPtr equirect = device->CreateLayerEquirect(window->GetLayer());
    layer = equirect;

    equirect->SetTextureRect(device::Eye::Right, device::EyeRect(0.0f, 0.5f, 1.0f, 0.5f));
    equirect->SetTextureRect(device::Eye::Left, device::EyeRect(0.0f, 0.0f, 1.0f, 0.5f));

    vrb::Matrix uvTransform = vrb::Matrix::Identity();
    uvTransform.ScaleInPlace(vrb::Vector(2.0f, 0.5f, 1.0f));
    uvTransform.TranslateInPlace(vrb::Vector(-0.5f, 0.0f, 0.0f));
    equirect->SetUVTransform(device::Eye::Left, uvTransform);
    uvTransform.TranslateInPlace(vrb::Vector(0.0f, 0.5f, 0.0f));
    equirect->SetUVTransform(device::Eye::Right, uvTransform);

    equirect->SetUseSameLayerForBothEyes(false);

    leftEye = create180LayerToggle(equirect);
    rightEye = create180LayerToggle(equirect);
  }

  vrb::TogglePtr createQuadProjectionLayer(const device::EyeRect& aLeftUVRect, const device::EyeRect& aRightUVRect) {
    vrb::CreationContextPtr create = context.lock();
    VRLayerSurfacePtr windowLayer = window->GetLayer();
    windowLayer->SetTextureRect(device::Eye::Left, aLeftUVRect);
    windowLayer->SetTextureRect(device::Eye::Right, aRightUVRect);
    mUseSameLayerForBothEyesBackup = windowLayer->GetUseSameLayerForBothEyes();
    windowLayer->SetUseSameLayerForBothEyes(false);
    layer = windowLayer;
    cylinderLayer = std::dynamic_pointer_cast<VRLayerCylinder>(windowLayer);
    if (cylinderLayer) {
      cylinderRotationBackup = cylinderLayer->GetRotation();
    }

    vrb::TransformPtr transform = vrb::Transform::Create(create);
    transform->SetTransform(window->GetTransform());
    transform->AddNode(VRLayerNode::Create(create, layer));
    vrb::TogglePtr result = vrb::Toggle::Create(create);
    result->AddNode(transform);

    return result;
  }

  vrb::TogglePtr createQuadProjection(device::EyeRect aUVRect) {
    vrb::CreationContextPtr create = context.lock();
    vrb::Vector min, max;
    window->GetWidgetMinAndMax(min, max);
    vrb::GeometryPtr geometry = Quad::CreateGeometry(create, min, max, aUVRect);
    vrb::ProgramPtr program = create->GetProgramFactory()->CreateProgram(create, vrb::FeatureSurfaceTexture);
    vrb::RenderStatePtr state = vrb::RenderState::Create(create);
    state->SetProgram(program);
    state->SetLightsEnabled(false);
    vrb::TexturePtr texture = std::dynamic_pointer_cast<vrb::Texture>(window->GetSurfaceTexture());
    state->SetTexture(texture);
    geometry->SetRenderState(state);

    vrb::TransformPtr transform = vrb::Transform::Create(create);
    transform->SetTransform(window->GetTransform());
    transform->AddNode(geometry);
    vrb::TogglePtr result = vrb::Toggle::Create(create);
    result->AddNode(transform);
    return result;
  }
};

void
VRVideo::SelectEye(device::Eye aEye) {
  if (m.layer) {
    m.layer->SetCurrentEye(aEye);
  }

  if (m.leftEye) {
    m.leftEye->ToggleAll(aEye == device::Eye::Left || !m.rightEye);
  }

  if (m.rightEye) {
    m.rightEye->ToggleAll(aEye == device::Eye::Right);
  }
}

vrb::NodePtr
VRVideo::GetRoot() const {
  return m.root;
}

void
VRVideo::Exit() {
  VRLayerSurfacePtr windowLayer = m.window->GetLayer();
  if (windowLayer) {
    windowLayer->SetTextureRect(device::Eye::Left, m.layerTextureBackup[0]);
    windowLayer->SetTextureRect(device::Eye::Right, m.layerTextureBackup[1]);
    windowLayer->SetWorldSize(m.mWorldWidthBackup, m.mWorlHeightBackup);
    windowLayer->SetUseSameLayerForBothEyes(m.mUseSameLayerForBothEyesBackup);
  }
  if (m.layer && m.layer != windowLayer) {
    DeviceDelegatePtr device = m.deviceWeak.lock();
    device->DeleteLayer(m.layer);
  }

  if (m.cylinderLayer) {
    m.cylinderLayer->SetRotation(m.cylinderRotationBackup);
    m.cylinderLayer = nullptr;
  }
  m.window->SetTextureAspectMode(Widget::TextureAspectMode::None);
}

void
VRVideo::SetReorientTransform(const vrb::Matrix& transform) {
  m.reorient = transform;
  m.applyRoot();
}

void
VRVideo::BeginGrab(const vrb::Matrix& aControllerTransform, const vrb::Vector& aHeadPosition) {
  m.grabbing = true;
  m.grabStartRotation = State::rotationOnly(aControllerTransform);
  m.grabStartOffset = m.offset;
  m.grabPivot = aHeadPosition;
}

void
VRVideo::UpdateGrab(const vrb::Matrix& aControllerTransform) {
  if (!m.grabbing) {
    return;
  }
  // Device-space rotation the hand made since the grab started (pointing direction + wrist roll),
  // applied 1:1 around the head so the screen orbits the viewer and tilts/rolls with the hand.
  const vrb::Matrix delta = State::rotationOnly(aControllerTransform)
      .PostMultiply(m.grabStartRotation.AfineInverse());
  const vrb::Matrix aroundHead = vrb::Matrix::Translation(m.grabPivot)
      .PostMultiply(delta)
      .PostMultiply(vrb::Matrix::Translation(-m.grabPivot));
  // offset lives inside the reoriented space: offset = R^-1 * G * R * offset0
  m.offset = m.reorient.AfineInverse()
      .PostMultiply(aroundHead)
      .PostMultiply(m.reorient)
      .PostMultiply(m.grabStartOffset);
  m.applyRoot();
}

void
VRVideo::EndGrab(const vrb::Matrix& aHeadTransform) {
  m.grabbing = false;
  if (m.headLocked) {
    // Keep the adjusted placement as the new head-relative one.
    m.headLockRelative = aHeadTransform.AfineInverse().PostMultiply(m.reorient.PostMultiply(m.offset));
  }
}

void
VRVideo::SetHeadLocked(bool aLocked, const vrb::Matrix& aHeadTransform) {
  m.headLocked = aLocked;
  if (!aLocked) {
    return;
  }
  if (m.isQuadProjection()) {
    // Put the screen straight ahead of the eyes at its current distance, facing them:
    // world screen = head * T(0,0,-d)  =>  relative root = T(0,0,-d) * W^-1
    const vrb::Matrix window = m.window->GetTransform();
    const vrb::Matrix current = m.reorient.PostMultiply(m.offset).PostMultiply(window);
    float distance = (current.GetTranslation() - aHeadTransform.GetTranslation()).Magnitude();
    distance = std::max(0.5f, distance);
    m.headLockRelative = vrb::Matrix::Translation(vrb::Vector(0.0f, 0.0f, -distance))
        .PostMultiply(window.AfineInverse());
  } else {
    // Spheres: centre the front of the video on the gaze.
    m.headLockRelative = vrb::Matrix::Identity();
  }
  UpdateHeadTransform(aHeadTransform);
}

bool
VRVideo::IsHeadLocked() const {
  return m.headLocked;
}

void
VRVideo::UpdateHeadTransform(const vrb::Matrix& aHeadTransform) {
  if (!m.headLocked || m.grabbing) {
    return;
  }
  // root = reorient * offset must equal head * relative
  m.offset = m.reorient.AfineInverse()
      .PostMultiply(aHeadTransform)
      .PostMultiply(m.headLockRelative);
  m.applyRoot();
}

bool
VRVideo::IsGrabbing() const {
  return m.grabbing;
}

void
VRVideo::Zoom(float aFactor) {
  // Spheres shrink below 1x through equirect2 angles (see OpenXRLayerEquirect); screens both ways.
  const float minZoom = m.isEquirectLayer() ? 0.3f : 0.08f;
  m.zoom = std::max(minZoom, std::min(m.zoom * aFactor, 10.0f));
  m.applyZoom();
}

const vrb::Matrix&
VRVideo::GetOffset() const {
  return m.offset;
}

float
VRVideo::GetZoom() const {
  return m.zoom;
}

bool
VRVideo::IsScreenProjection() const {
  return m.isQuadProjection();
}

void
VRVideo::SetPlacement(const vrb::Matrix& aOffset, float aZoom) {
  m.offset = aOffset;
  m.zoom = m.isEquirectLayer() ? std::max(0.3f, aZoom) : aZoom;
  m.applyRoot();
  m.applyZoom();
}

void
VRVideo::ResetPlacement() {
  m.headLocked = false;
  m.offset = vrb::Matrix::Identity();
  m.zoom = 1.0f;
  m.grabbing = false;
  m.applyRoot();
  m.applyZoom();
}

VRVideoPtr
VRVideo::Create(vrb::CreationContextPtr aContext,
                const WidgetPtr& aWindow,
                const VRVideoProjection aProjection,
                const DeviceDelegatePtr& aDevice) {
  VRVideoPtr result = std::make_shared<vrb::ConcreteClass<VRVideo, VRVideo::State> >(aContext);
  result->m.deviceWeak = aDevice;
  result->m.Initialize(aWindow, aProjection);
  return result;
}


VRVideo::VRVideo(State& aState, vrb::CreationContextPtr& aContext) : m(aState) {
  m.context = aContext;
}

} // namespace crow
