import UIKit
import WebKit
import AVFoundation
import AppTrackingTransparency
import GoogleMobileAds
import UserMessagingPlatform
import StoreKit

let HOME = URL(string: "https://trot.jmv1.app/")!

@main
final class AppDelegate: UIResponder, UIApplicationDelegate {
    func application(_ application: UIApplication, didFinishLaunchingWithOptions launchOptions: [UIApplication.LaunchOptionsKey: Any]?) -> Bool {
        // 화면을 꺼도 방송이 계속 나오도록
        try? AVAudioSession.sharedInstance().setCategory(.playback, mode: .default, options: [])
        try? AVAudioSession.sharedInstance().setActive(true)
        return true
    }
    func application(_ application: UIApplication, configurationForConnecting session: UISceneSession, options: UIScene.ConnectionOptions) -> UISceneConfiguration {
        let c = UISceneConfiguration(name: "Default", sessionRole: session.role)
        c.delegateClass = SceneDelegate.self
        return c
    }
}

final class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options: UIScene.ConnectionOptions) {
        guard let ws = scene as? UIWindowScene else { return }
        let w = UIWindow(windowScene: ws)
        w.rootViewController = RadioController()
        w.makeKeyAndVisible()
        window = w
    }
}

final class RadioController: UIViewController, WKNavigationDelegate, WKUIDelegate, BannerViewDelegate, WKScriptMessageHandler {
    var web: WKWebView!
    let shop = Shop()
    var banner: BannerView!
    var bannerH: NSLayoutConstraint!
    var offline: UIView!
    let ads = Ads()

    override var preferredStatusBarStyle: UIStatusBarStyle { .darkContent }

    override func viewDidLoad() {
        super.viewDidLoad()
        view.backgroundColor = UIColor(red: 1, green: 0.98, blue: 0.96, alpha: 1)
        let cfg = WKWebViewConfiguration()
        cfg.allowsInlineMediaPlayback = true
        cfg.mediaTypesRequiringUserActionForPlayback = []
        cfg.websiteDataStore = .default()
        cfg.applicationNameForUserAgent = "TrotBangsongIOS/1.3"
        let pay = "window.TrotPay={store:function(){return 'apple'},buy:function(id){webkit.messageHandlers.trotPay.postMessage({a:'buy',id:String(id)})},finishBuy:function(t){webkit.messageHandlers.trotPay.postMessage({a:'finish',id:String(t)})},restoreBuy:function(){webkit.messageHandlers.trotPay.postMessage({a:'restore',id:''})},review:function(){webkit.messageHandlers.trotPay.postMessage({a:'review',id:''})}};"
        cfg.userContentController.addUserScript(WKUserScript(source: pay, injectionTime: .atDocumentStart, forMainFrameOnly: true))
        cfg.userContentController.add(self, name: "trotPay")
        web = WKWebView(frame: .zero, configuration: cfg)
        web.navigationDelegate = self
        web.uiDelegate = self
        web.allowsBackForwardNavigationGestures = false
        web.scrollView.contentInsetAdjustmentBehavior = .never
        web.isOpaque = false
        web.backgroundColor = view.backgroundColor
        web.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(web)

        banner = BannerView(adSize: AdSizeBanner)
        banner.adUnitID = Ads.bannerID
        banner.rootViewController = self
        banner.delegate = self
        banner.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(banner)
        bannerH = banner.heightAnchor.constraint(equalToConstant: 0)

        NSLayoutConstraint.activate([
            web.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            web.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            web.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor),
            web.bottomAnchor.constraint(equalTo: banner.topAnchor),
            banner.centerXAnchor.constraint(equalTo: view.centerXAnchor),
            banner.widthAnchor.constraint(equalTo: view.widthAnchor),
            bannerH,
            banner.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor)])

        offline = makeOffline()
        shop.send = { [weak self] code in self?.web.evaluateJavaScript(code, completionHandler: nil) }
        shop.listen()
        // 트롯 TV: 앱이 가려지면 유튜브 영상은 반드시 멈추고(유튜브 정책), 보고 있었다면 라디오로 이어 듣기
        NotificationCenter.default.addObserver(forName: UIApplication.willResignActiveNotification, object: nil, queue: .main) { [weak self] _ in
            self?.web.evaluateJavaScript("window.tvHide&&window.tvHide()", completionHandler: nil)
        }
        NotificationCenter.default.addObserver(forName: UIApplication.didEnterBackgroundNotification, object: nil, queue: .main) { [weak self] _ in
            self?.web.evaluateJavaScript("window.tvHide&&window.tvHide()", completionHandler: nil)
        }
        web.load(URLRequest(url: HOME, cachePolicy: .reloadRevalidatingCacheData))
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        ads.start(from: self) { [weak self] in
            guard let self else { return }
            let w = self.view.frame.inset(by: self.view.safeAreaInsets).width
            self.banner.adSize = currentOrientationAnchoredAdaptiveBanner(width: w)
            self.banner.load(Request())
        }
    }

    // 배너는 광고가 실제로 들어왔을 때만 자리를 차지
    func bannerViewDidReceiveAd(_ bannerView: BannerView) {
        bannerH.constant = bannerView.adSize.size.height
        UIView.animate(withDuration: 0.2) { self.view.layoutIfNeeded() }
    }
    func bannerView(_ bannerView: BannerView, didFailToReceiveAdWithError error: Error) {
        bannerH.constant = 0
    }

    // 우리 방송 주소는 앱 안에서, 유튜브 등 바깥 주소는 사파리·유튜브 앱으로
    func webView(_ webView: WKWebView, decidePolicyFor action: WKNavigationAction, decisionHandler: @escaping (WKNavigationActionPolicy) -> Void) {
        guard let url = action.request.url else { return decisionHandler(.cancel) }
        let host = url.host ?? ""
        if url.scheme == "about" || url.scheme == "blob" || url.scheme == "data" || host.hasSuffix("jmv1.app") {
            return decisionHandler(.allow)
        }
        if action.targetFrame?.isMainFrame == false { return decisionHandler(.allow) }
        UIApplication.shared.open(url)
        decisionHandler(.cancel)
    }
    func webView(_ webView: WKWebView, createWebViewWith configuration: WKWebViewConfiguration, for action: WKNavigationAction, windowFeatures: WKWindowFeatures) -> WKWebView? {
        if let url = action.request.url { UIApplication.shared.open(url) }
        return nil
    }
    // 말로 사연 남기기(마이크)
    func webView(_ webView: WKWebView, requestMediaCapturePermissionFor origin: WKSecurityOrigin, initiatedByFrame frame: WKFrameInfo, type: WKMediaCaptureType, decisionHandler: @escaping (WKPermissionDecision) -> Void) {
        decisionHandler(origin.host.hasSuffix("jmv1.app") ? .grant : .deny)
    }
    func webView(_ webView: WKWebView, runJavaScriptAlertPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping () -> Void) {
        let a = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "확인", style: .default) { _ in completionHandler() })
        present(a, animated: true)
    }
    func webView(_ webView: WKWebView, runJavaScriptConfirmPanelWithMessage message: String, initiatedByFrame frame: WKFrameInfo, completionHandler: @escaping (Bool) -> Void) {
        let a = UIAlertController(title: nil, message: message, preferredStyle: .alert)
        a.addAction(UIAlertAction(title: "취소", style: .cancel) { _ in completionHandler(false) })
        a.addAction(UIAlertAction(title: "확인", style: .default) { _ in completionHandler(true) })
        present(a, animated: true)
    }

    // 인터넷이 끊겼을 때
    func webView(_ webView: WKWebView, didFail navigation: WKNavigation!, withError error: Error) { showOffline() }
    func webView(_ webView: WKWebView, didFailProvisionalNavigation navigation: WKNavigation!, withError error: Error) { showOffline() }
    func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) { offline.isHidden = true }
    func webViewWebContentProcessDidTerminate(_ webView: WKWebView) { webView.reload() }

    func userContentController(_ c: WKUserContentController, didReceive m: WKScriptMessage) {
        guard let b = m.body as? [String: Any], let a = b["a"] as? String else { return }
        let id = b["id"] as? String ?? ""
        switch a {
        case "buy": shop.buy(id)
        case "finish": shop.finish(id)
        case "restore": shop.restore()
        case "review":
            // 애플 정책: 별점 요청은 애플 기본 창으로만 (1년에 3번까지 실제로 뜸)
            if let sc = view.window?.windowScene { AppStore.requestReview(in: sc) }
        default: break
        }
    }

    func showOffline() { offline.isHidden = false; view.bringSubviewToFront(offline) }
    func makeOffline() -> UIView {
        let v = UIView(); v.backgroundColor = view.backgroundColor; v.isHidden = true
        v.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(v)
        NSLayoutConstraint.activate([v.leadingAnchor.constraint(equalTo: view.leadingAnchor), v.trailingAnchor.constraint(equalTo: view.trailingAnchor),
                                     v.topAnchor.constraint(equalTo: view.topAnchor), v.bottomAnchor.constraint(equalTo: view.bottomAnchor)])
        let l = UILabel(); l.text = "인터넷 연결을 확인해 주세요"; l.font = .systemFont(ofSize: 24, weight: .bold); l.textAlignment = .center
        let b = UIButton(type: .system); b.setTitle("다시 연결", for: .normal); b.titleLabel?.font = .systemFont(ofSize: 24, weight: .bold)
        b.backgroundColor = UIColor(red: 0.78, green: 0.06, blue: 0.18, alpha: 1); b.setTitleColor(.white, for: .normal); b.layer.cornerRadius = 28
        b.addAction(UIAction { [weak self] _ in self?.web.load(URLRequest(url: HOME)) }, for: .touchUpInside)
        let s = UIStackView(arrangedSubviews: [l, b]); s.axis = .vertical; s.spacing = 24; s.translatesAutoresizingMaskIntoConstraints = false
        v.addSubview(s)
        NSLayoutConstraint.activate([s.centerXAnchor.constraint(equalTo: v.centerXAnchor), s.centerYAnchor.constraint(equalTo: v.centerYAnchor),
                                     b.widthAnchor.constraint(equalToConstant: 220), b.heightAnchor.constraint(equalToConstant: 56)])
        return v
    }
}

// 광고: 추적 허용 창(ATT) → 동의(UMP) → 배너
final class Ads {
    static let bannerID = "ca-app-pub-1508731247740154/6437927479"
    private var started = false, begun = false
    func start(from vc: UIViewController, ready: @escaping () -> Void) {
        guard !started else { return }
        started = true
        let go: () -> Void = { [weak self] in
            DispatchQueue.main.async { self?.begin(ready) }
        }
        ConsentInformation.shared.requestConsentInfoUpdate(with: RequestParameters()) { _ in
            DispatchQueue.main.async {
                ConsentForm.loadAndPresentIfRequired(from: vc) { _ in
                    if #available(iOS 14, *) {
                        ATTrackingManager.requestTrackingAuthorization { _ in go() }
                    } else { go() }
                }
            }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 10) { go() }
    }
    private func begin(_ ready: @escaping () -> Void) {
        guard !begun, ConsentInformation.shared.canRequestAds else { return }
        begun = true
        MobileAds.shared.start { _ in DispatchQueue.main.async { ready() } }
    }
}

// 크레딧 충전 (StoreKit 2 소모성 상품) — 서버(/api/iap/verify)가 JWS를 확인한 뒤 finish
final class Shop {
    var send: ((String) -> Void)?
    private var held: [String: Transaction] = [:]
    private var updates: Task<Void, Never>?

    func listen() {
        updates = Task { [weak self] in
            for await r in Transaction.updates { await self?.handle(r) }
        }
    }
    @MainActor private func js(_ code: String) { send?(code) }
    @MainActor private func fail(_ why: String) { js("window.onBuyFail&&window.onBuyFail('\(why)')") }

    @MainActor private func handle(_ r: VerificationResult<Transaction>) {
        let t: Transaction
        switch r { case .verified(let v): t = v; case .unverified(let v, _): t = v }
        if t.revocationDate != nil { return }
        let key = String(t.id)
        held[key] = t
        let o: [String: Any] = ["store": "apple", "jws": r.jwsRepresentation, "token": key, "product": t.productID]
        if let d = try? JSONSerialization.data(withJSONObject: o), let s = String(data: d, encoding: .utf8) {
            js("window.onPurchase&&window.onPurchase(\(s))")
        }
    }

    func buy(_ id: String) {
        Task { @MainActor in
            do {
                guard let p = try await Product.products(for: [id]).first else { fail("item"); return }
                let res = try await p.purchase()
                switch res {
                case .success(let r): handle(r)
                case .userCancelled: fail("cancel")
                case .pending: fail("pending")
                @unknown default: fail("error")
                }
            } catch { fail("error") }
        }
    }

    func finish(_ id: String) {
        Task { @MainActor in
            if let t = held.removeValue(forKey: id) { await t.finish(); return }
            for await r in Transaction.unfinished {
                if case .verified(let t) = r, String(t.id) == id { await t.finish() }
            }
        }
    }

    func restore() {
        Task { @MainActor in
            for await r in Transaction.unfinished { handle(r) }
        }
    }
}
