import AVFoundation
import UIKit
import UniformTypeIdentifiers

/// `pytauri_wheel.camera`
final class CameraPlugin: Plugin, UIImagePickerControllerDelegate, UINavigationControllerDelegate {
  private var answer: CheckedContinuation<[UIImagePickerController.InfoKey: Any]?, Never>?

  override func setup() {
    // whether a picture (or a video) was written to `path`; false if the user gave up
    command("capture") { [unowned self] call in
      let file = URL(fileURLWithPath: try call.string("path"))
      let video = try call.bool("video")
      guard UIImagePickerController.isSourceTypeAvailable(.camera) else {
        throw PluginError("there is no camera")
      }
      if !(await AVCaptureDevice.requestAccess(for: .video)) { throw PluginError("the camera is not allowed") }
      if answer != nil { throw PluginError("the camera is open already") }
      let picker = UIImagePickerController()
      picker.sourceType = .camera
      picker.mediaTypes = [(video ? UTType.movie : .image).identifier]
      picker.videoQuality = .typeHigh
      picker.delegate = self
      let parent = try viewController
      let info = await withCheckedContinuation { answer in
        self.answer = answer
        parent.present(picker, animated: true)
      }
      guard let info else { return false }
      if video {
        guard let url = info[.mediaURL] as? URL else { throw PluginError("no video") }
        try await export(url, to: file)
      } else {
        guard let data = (info[.originalImage] as? UIImage)?.jpegData(compressionQuality: 0.9) else {
          throw PluginError("no picture")
        }
        try data.write(to: file, options: .atomic)
      }
      return true
    }
  }

  /// The camera makes QuickTime files.
  private func export(_ url: URL, to file: URL) async throws {
    defer { try? FileManager.default.removeItem(at: url) }
    try? FileManager.default.removeItem(at: file)
    let video = AVURLAsset(url: url)
    guard let session = AVAssetExportSession(asset: video, presetName: AVAssetExportPresetPassthrough) else {
      throw PluginError("the video cannot be read")
    }
    session.outputURL = file
    session.outputFileType = .mp4
    await session.export()
    if let error = session.error { throw error }
  }

  private func finish(_ picker: UIImagePickerController, _ info: [UIImagePickerController.InfoKey: Any]?) {
    picker.dismiss(animated: true)
    answer?.resume(returning: info)
    answer = nil
  }

  func imagePickerController(
    _ picker: UIImagePickerController, didFinishPickingMediaWithInfo info: [UIImagePickerController.InfoKey: Any]
  ) { finish(picker, info) }

  func imagePickerControllerDidCancel(_ picker: UIImagePickerController) { finish(picker, nil) }
}
