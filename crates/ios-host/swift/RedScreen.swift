import UIKit

/// Python is over, because of an error, before the window of the app: tell the user.
@MainActor func showFailure(_ message: String) -> Never {
  FailureDelegate.message = message
  UIApplicationMain(CommandLine.argc, CommandLine.unsafeArgv, nil, NSStringFromClass(FailureDelegate.self))
  exit(1)
}

private final class FailureDelegate: UIResponder, UIApplicationDelegate {
  static var message = ""
  var window: UIWindow?

  func application(
    _: UIApplication, didFinishLaunchingWithOptions _: [UIApplication.LaunchOptionsKey: Any]? = nil
  ) -> Bool {
    let window = UIWindow(frame: UIScreen.main.bounds)
    #if DEBUG
      window.rootViewController = RedScreen(message: Self.message)
    #else
      window.rootViewController = UIViewController()
    #endif
    window.makeKeyAndVisible()
    self.window = window
    #if !DEBUG
      window.backgroundColor = .systemBackground
      let info = Bundle.main.infoDictionary
      let alert = UIAlertController(
        title: info?["CFBundleDisplayName"] as? String,
        // the error itself is in the logs
        message: "The app stopped because of an error.", preferredStyle: .alert)
      alert.addAction(UIAlertAction(title: "OK", style: .default) { _ in exit(1) })
      window.rootViewController?.present(alert, animated: false)
    #endif
    return true
  }
}

/// An error of Python at the start, over the whole screen, in debug builds: there is no page yet
/// to show it in. The same look as the one of `pytauri-next dev` (`_red_screen.py`).
///
/// `message`: the error, an empty line, then the lines of code that led to it.
private final class RedScreen: UIViewController {
  private static let red = UIColor(red: 0x8E / 255, green: 0x1B / 255, blue: 0x1B / 255, alpha: 1)
  private let message: String

  init(message: String) {
    self.message = message
    super.init(nibName: nil, bundle: nil)
  }

  required init?(coder _: NSCoder) { nil }

  override var preferredStatusBarStyle: UIStatusBarStyle { .lightContent }

  private func label(_ text: String, _ size: CGFloat, _ color: UIColor = .white, code: Bool = false) -> UIView {
    let view = UITextView()
    view.text = text
    view.font = code ? .monospacedSystemFont(ofSize: size, weight: .regular) : .systemFont(ofSize: size)
    view.textColor = color
    view.backgroundColor = .clear
    view.isEditable = false
    view.isScrollEnabled = false
    view.textContainerInset = .zero
    view.textContainer.lineFragmentPadding = 0
    return view
  }

  override func viewDidLoad() {
    view.backgroundColor = Self.red
    let parts = message.components(separatedBy: "\n\n")
    let places = parts.dropFirst().joined(separator: "\n\n")
    var copy = UIButton.Configuration.filled()
    copy.title = "Copy"
    copy.baseBackgroundColor = .white
    copy.baseForegroundColor = Self.red
    copy.contentInsets = .init(top: 12, leading: 20, bottom: 12, trailing: 20)
    let button = UIButton(configuration: copy)
    button.addAction(
      UIAction { [message] _ in
        UIPasteboard.general.string = message
        button.configuration?.title = "Copied"
      }, for: .touchUpInside)

    let page = UIStackView(arrangedSubviews: [
      label("The app cannot start", 16),
      label(parts[0], 20, code: true),
      label(places, 14, UIColor(red: 1, green: 224 / 255, blue: 138 / 255, alpha: 1), code: true),
      label("Fix it and save: the app starts again.", 16),
      button,
    ])
    page.axis = .vertical
    page.alignment = .leading
    page.spacing = 16
    page.translatesAutoresizingMaskIntoConstraints = false
    let scroll = UIScrollView()
    scroll.translatesAutoresizingMaskIntoConstraints = false
    scroll.addSubview(page)
    view.addSubview(scroll)
    let content = scroll.contentLayoutGuide
    NSLayoutConstraint.activate([
      scroll.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
      scroll.bottomAnchor.constraint(equalTo: view.bottomAnchor),
      scroll.leadingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.leadingAnchor),
      scroll.trailingAnchor.constraint(equalTo: view.safeAreaLayoutGuide.trailingAnchor),
      page.topAnchor.constraint(equalTo: content.topAnchor, constant: 24),
      page.bottomAnchor.constraint(equalTo: content.bottomAnchor, constant: -24),
      page.leadingAnchor.constraint(equalTo: content.leadingAnchor, constant: 20),
      page.trailingAnchor.constraint(equalTo: content.trailingAnchor, constant: -20),
      page.widthAnchor.constraint(equalTo: scroll.frameLayoutGuide.widthAnchor, constant: -40),
    ])
  }
}
