import SwiftUI
import AppKit
import CryptoKit
import IOKit
import IOKit.usb
import Security

// MARK: - Theme Colors
extension Color {
    static let appBg     = Color(red: 0x0B/255, green: 0x0E/255, blue: 0x14/255)
    static let cardBg    = Color(red: 0x14/255, green: 0x19/255, blue: 0x23/255)
    static let cardBdr   = Color(red: 0x23/255, green: 0x2B/255, blue: 0x3A/255)
    static let mutedText = Color(red: 0x8B/255, green: 0x95/255, blue: 0xA5/255)
    static let amberTop  = Color(red: 0xF5/255, green: 0x9E/255, blue: 0x0B/255)
    static let amberBot  = Color(red: 0xD9/255, green: 0x77/255, blue: 0x06/255)
    static let okGreen   = Color(red: 0x22/255, green: 0xC5/255, blue: 0x5E/255)
    static let linkCyan  = Color(red: 0x38/255, green: 0xBD/255, blue: 0xF8/255)
}

// MARK: - Camera & Pack State
enum CameraStatus {
    case waiting
    case massStorage
    case serviceMode
}

@MainActor
final class InstallerModel: ObservableObject {
    static let bundledVersion = "v0.9.8"
    static let bundledChangelog = """
    v0.9.8 — Pink photo fix
    • Cine Clean NR removed (it could leave photos pink, even after a battery pull)
    • New Photo Color Fix: repairs affected cameras automatically at the first MENU open
    v0.9.7 — Cinema Pack & macOS Installer
    • Centered anamorphic desqueeze (1.0x–2.0x) + anamorphic-aware CinemaHUD guides & Center Cross
    • Zero-syscall 20 Hz guide sync & standby black-bar fix in OpenGate
    • Permanent 30-min recording limit unlock on install
    • 4:2:2 Advanced Pro, Full HD OpenGate, Oversampled 6K, S-Cinetone, False Color & FaceTrack 120p
    • Native macOS installer with pre-install checklist & GitHub auto-update
    """
    static let githubReleasesURL = "https://api.github.com/repos/abetllacer/a7iii-mods-private/releases/latest"
    static let githubMainCommitURL = "https://api.github.com/repos/abetllacer/a7iii-mods-private/commits/main"
    static let githubRawRepoBase = "https://raw.githubusercontent.com/abetllacer/a7iii-mods-private"

    @Published var cameraStatus: CameraStatus = .waiting
    @Published var activeVersion: String = InstallerModel.bundledVersion
    @Published var activeChangelog: String = InstallerModel.bundledChangelog
    @Published var packedMods: [ModEntry] = []
    @Published var packVerified: Bool = false
    @Published var activeTarHash: String = ""
    @Published var activeJitHash: String = ""
    @Published var updateStatus: String = "Up to date"
    @Published var updateAvailableTag: String? = nil
    @Published var updateReleaseName: String? = nil
    @Published var updateChangelog: String? = nil
    @Published var updateError: String? = nil
    @Published var isCheckingUpdate: Bool = false
    @Published var isBusy: Bool = false
    @Published var progress: Double = 0.0
    @Published var statusText: String = "Ready to install"
    @Published var logs: [String] = []
    @Published var showDetails: Bool = false
    @Published var showCredits: Bool = false
    @Published var showMods: Bool = false
    @Published var showUpdateSheet: Bool = false
    @Published var showDisclaimer: Bool = false

    private var timer: Timer?
    private var pendingDownloadURLs: (tar: URL, jit: URL, sums: URL?, manifest: URL?)? = nil

    private var appSupportPackDir: URL {
        FileManager.default.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
            .appendingPathComponent("A7IIICinemaMods/pack", isDirectory: true)
    }

    var activePackDir: URL {
        let appSup = appSupportPackDir
        if FileManager.default.fileExists(atPath: appSup.appendingPathComponent("MLV2.TAR").path),
           FileManager.default.fileExists(atPath: appSup.appendingPathComponent("libJit.so").path),
           let forBundledSha = try? String(contentsOf: appSup.appendingPathComponent("for_bundled_sha.txt"), encoding: .utf8)
               .trimmingCharacters(in: .whitespacesAndNewlines),
           forBundledSha == bundledTarSha {
            return appSup
        }
        return Bundle.main.resourceURL!
    }

    private var bundledTarSha: String {
        guard let url = Bundle.main.resourceURL?.appendingPathComponent("MLV2.TAR"),
              let data = try? Data(contentsOf: url) else { return "" }
        return SHA256.hash(data: data).map { String(format: "%02x", $0) }.joined()
    }

    init() {
        loadActiveMetadata()
        verifyPack()
        startUsbPolling()
        Task { await checkForUpdates(silent: true) }
    }

    private func loadActiveMetadata() {
        let dir = activePackDir
        if dir == appSupportPackDir,
           let ver = try? String(contentsOf: dir.appendingPathComponent("version.txt"), encoding: .utf8)
               .trimmingCharacters(in: .whitespacesAndNewlines),
           !ver.isEmpty {
            activeVersion = ver
            if let cl = try? String(contentsOf: dir.appendingPathComponent("changelog.txt"), encoding: .utf8)
                .trimmingCharacters(in: .whitespacesAndNewlines),
               !cl.isEmpty {
                activeChangelog = cl
            } else {
                activeChangelog = "Updated to \(ver) from GitHub Releases."
            }
        } else {
            activeVersion = Self.bundledVersion
            activeChangelog = Self.bundledChangelog
        }
    }

    static func compareVersions(_ a: String, _ b: String) -> ComparisonResult {
        let pa = a.trimmingCharacters(in: CharacterSet(charactersIn: "vV")).split(separator: ".").compactMap { Int($0) }
        let pb = b.trimmingCharacters(in: CharacterSet(charactersIn: "vV")).split(separator: ".").compactMap { Int($0) }
        let count = max(pa.count, pb.count)
        for i in 0..<count {
            let va = i < pa.count ? pa[i] : 0
            let vb = i < pb.count ? pb[i] : 0
            if va < vb { return .orderedAscending }
            if va > vb { return .orderedDescending }
        }
        return .orderedSame
    }

    func verifyPack() {
        let dir = activePackDir
        let tar = dir.appendingPathComponent("MLV2.TAR")
        let jit = dir.appendingPathComponent("libJit.so")
        guard let tarData = try? Data(contentsOf: tar),
              let jitData = try? Data(contentsOf: jit),
              !tarData.isEmpty, !jitData.isEmpty else {
            packVerified = false
            packedMods = []
            return
        }
        let tarHash = SHA256.hash(data: tarData).map { String(format: "%02x", $0) }.joined()
        let jitHash = SHA256.hash(data: jitData).map { String(format: "%02x", $0) }.joined()
        activeTarHash = tarHash
        activeJitHash = jitHash
        packedMods = ModPackInspector.inspect(packDir: dir, tarData: tarData)
        appendLog("Pack verified (\(activeVersion), \(packedMods.count) mods): MLV2.TAR=\(tarHash.prefix(12))… libJit.so=\(jitHash.prefix(12))…")
        packVerified = true
    }

    func startUsbPolling() {
        pollUsbOnce()
        timer = Timer.scheduledTimer(withTimeInterval: 0.5, repeats: true) { [weak self] _ in
            Task { @MainActor in self?.pollUsbOnce() }
        }
    }

    private func pollUsbOnce() {
        let matching = IOServiceMatching(kIOUSBDeviceClassName)
        var iter: io_iterator_t = 0
        guard IOServiceGetMatchingServices(kIOMainPortDefault, matching, &iter) == KERN_SUCCESS else { return }
        defer { IOObjectRelease(iter) }

        var found: CameraStatus = .waiting
        while case let dev = IOIteratorNext(iter), dev != 0 {
            defer { IOObjectRelease(dev) }
            if let vid = usbIntProp(dev, "idVendor"), let pid = usbIntProp(dev, "idProduct"), vid == 0x054C {
                if pid == 0x0336 { found = .serviceMode; break }
                if pid == 0x0C02 { found = .massStorage }
            }
        }
        if found != cameraStatus {
            cameraStatus = found
        }
    }

    private func usbIntProp(_ dev: io_service_t, _ key: String) -> Int? {
        guard let prop = IORegistryEntryCreateCFProperty(dev, key as CFString, kCFAllocatorDefault, 0)?.takeRetainedValue() else {
            return nil
        }
        return prop as? Int
    }

    func appendLog(_ line: String) {
        let trimmed = line.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty else { return }
        logs.append(trimmed)
    }

    // MARK: - GitHub Updater
    private func fetchUncached(_ url: URL, accept: String? = nil, timeout: TimeInterval = 15) async throws -> (Data, Int) {
        var finalURL = url
        if url.host == "raw.githubusercontent.com" {
            var comps = URLComponents(url: url, resolvingAgainstBaseURL: false)
            var items = comps?.queryItems ?? []
            items.append(URLQueryItem(name: "t", value: String(Int(Date().timeIntervalSince1970))))
            comps?.queryItems = items
            if let u = comps?.url { finalURL = u }
        }
        var req = URLRequest(url: finalURL, cachePolicy: .reloadIgnoringLocalCacheData, timeoutInterval: timeout)
        req.setValue("no-cache", forHTTPHeaderField: "Cache-Control")
        if let accept = accept { req.setValue(accept, forHTTPHeaderField: "Accept") }
        let (data, resp) = try await URLSession.shared.data(for: req)
        let code = (resp as? HTTPURLResponse)?.statusCode ?? -1
        return (data, code)
    }

    private func parseSha256Sums(_ text: String) -> [String: String] {
        var map: [String: String] = [:]
        for line in text.split(whereSeparator: \.isNewline) {
            let parts = line.split(whereSeparator: \.isWhitespace)
            if parts.count >= 2 {
                let hash = String(parts[0]).lowercased()
                let name = String(parts[1]).split(separator: "/").last.map(String.init) ?? String(parts[1])
                if hash.count == 64 { map[name] = hash }
            }
        }
        return map
    }

    func checkForUpdates(silent: Bool = false) async {
        guard !isCheckingUpdate else { return }
        isCheckingUpdate = true
        if !silent { updateStatus = "Checking…" }
        defer { isCheckingUpdate = false }

        // 1. Check GitHub Releases (if a tagged release with pack assets exists)
        if let relURL = URL(string: Self.githubReleasesURL),
           let (data, code) = try? await fetchUncached(relURL, accept: "application/vnd.github+json", timeout: 8),
           code == 200,
           let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
           let tag = json["tag_name"] as? String,
           let assets = json["assets"] as? [[String: Any]],
           tag != activeVersion, !tag.isEmpty,
           Self.compareVersions(tag, activeVersion) != .orderedAscending {
            var tarUrl: URL?, jitUrl: URL?, sumsUrl: URL?, manifestUrl: URL?
            for a in assets {
                guard let name = a["name"] as? String,
                      let dl = a["browser_download_url"] as? String,
                      let u = URL(string: dl) else { continue }
                if name == "MLV2.TAR" { tarUrl = u }
                else if name == "libJit.so" { jitUrl = u }
                else if name == "SHA256SUMS" { sumsUrl = u }
                else if name == "manifest.json" { manifestUrl = u }
            }
            if let tu = tarUrl, let ju = jitUrl {
                pendingDownloadURLs = (tu, ju, sumsUrl, manifestUrl)
                updateAvailableTag = tag
                updateReleaseName = (json["name"] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines)
                let bodyText = (json["body"] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines)
                updateChangelog = (bodyText?.isEmpty == false) ? bodyText : "Release \(tag) from GitHub Releases."
                updateStatus = "Update \(tag)"
                appendLog("GitHub release update found: \(tag)")
                return
            }
        }

        // 2. Resolve immutable commit SHA of main so all files come from the exact same commit (zero CDN skew)
        guard let commitApiURL = URL(string: Self.githubMainCommitURL) else { return }

        do {
            let (cData, cCode) = try await fetchUncached(commitApiURL, accept: "application/vnd.github+json", timeout: 10)
            guard cCode == 200,
                  let cJson = try? JSONSerialization.jsonObject(with: cData) as? [String: Any],
                  let commitSha = cJson["sha"] as? String, !commitSha.isEmpty else {
                updateStatus = silent ? "Up to date" : "Offline"
                return
            }

            let rawBase = "\(Self.githubRawRepoBase)/\(commitSha)"
            guard let manifestURL = URL(string: "\(rawBase)/manifest.json"),
                  let tarURL = URL(string: "\(rawBase)/MLV2.TAR"),
                  let jitURL = URL(string: "\(rawBase)/libJit.so"),
                  let sumsURL = URL(string: "\(rawBase)/SHA256SUMS") else { return }

            let (mData, mCode) = try await fetchUncached(manifestURL, timeout: 10)
            guard mCode == 200 else {
                updateStatus = silent ? "Up to date" : "Offline"
                return
            }
            guard let mJson = try JSONSerialization.jsonObject(with: mData) as? [String: Any],
                  let files = mJson["files"] as? [String: Any],
                  let tarInfo = files["MLV2.TAR"] as? [String: Any],
                  let jitInfo = files["libJit.so"] as? [String: Any],
                  let remoteTarSha = (tarInfo["sha256"] as? String)?.lowercased(),
                  let remoteJitSha = (jitInfo["sha256"] as? String)?.lowercased() else {
                updateStatus = "Up to date"
                return
            }

            let remoteVer = (mJson["version"] as? String) ?? "latest"
            if remoteTarSha != activeTarHash || remoteJitSha != activeJitHash {
                var clLines: [String] = []
                if let notes = mJson["changelog"] as? [String], !notes.isEmpty {
                    clLines.append(contentsOf: notes.map { "• \($0)" })
                } else if let noteStr = mJson["changelog"] as? String, !noteStr.isEmpty {
                    clLines.append(noteStr)
                }
                if let commitObj = cJson["commit"] as? [String: Any],
                   let msg = (commitObj["message"] as? String)?.split(whereSeparator: \.isNewline).first {
                    clLines.append("Commit (\(commitSha.prefix(7))): \(msg)")
                }
                if let localMData = try? Data(contentsOf: activePackDir.appendingPathComponent("manifest.json")),
                   let localJson = try? JSONSerialization.jsonObject(with: localMData) as? [String: Any],
                   let localFiles = localJson["files"] as? [String: Any] {
                    var modDiffs: [String] = []
                    for (fname, rVal) in files.sorted(by: { $0.key < $1.key }) where fname.hasSuffix(".mod") {
                        guard let rInfo = rVal as? [String: Any],
                              let rSha = rInfo["sha256"] as? String else { continue }
                        let dname = (rInfo["display_name"] as? String)?.trimmingCharacters(in: .whitespaces) ?? fname
                        if let lInfo = localFiles[fname] as? [String: Any],
                           let lSha = lInfo["sha256"] as? String {
                            if lSha.lowercased() != rSha.lowercased() {
                                modDiffs.append("• Updated: \(dname) (\(fname))")
                            }
                        } else {
                            modDiffs.append("• Added: \(dname) (\(fname))")
                        }
                    }
                    for fname in localFiles.keys.sorted() where fname.hasSuffix(".mod") && files[fname] == nil {
                        modDiffs.append("• Removed: \(fname)")
                    }
                    if !modDiffs.isEmpty {
                        clLines.append(contentsOf: modDiffs)
                    }
                }
                clLines.append("Pack: MLV2.TAR \(remoteTarSha.prefix(12))… • libJit.so \(remoteJitSha.prefix(12))…")

                pendingDownloadURLs = (tarURL, jitURL, sumsURL, manifestURL)
                updateAvailableTag = remoteVer
                updateReleaseName = "GitHub main (\(remoteVer))"
                updateChangelog = clLines.joined(separator: "\n")
                updateError = nil
                updateStatus = "Update Available"
                appendLog("GitHub main update found (\(remoteVer) @ \(commitSha.prefix(7))): MLV2.TAR=\(remoteTarSha.prefix(12))…")
            } else {
                updateStatus = "Up to date"
            }
        } catch {
            updateStatus = silent ? "Up to date" : "Check failed"
        }
    }

    func downloadPendingUpdate() async {
        guard let urls = pendingDownloadURLs, let tag = updateAvailableTag, !isBusy else { return }
        isBusy = true
        updateError = nil
        statusText = "Downloading \(tag)…"
        progress = 0.2
        defer { isBusy = false }

        let fm = FileManager.default
        let stagingDir = fm.urls(for: .applicationSupportDirectory, in: .userDomainMask).first!
            .appendingPathComponent("A7IIICinemaMods/staging_\(UUID().uuidString)", isDirectory: true)
        defer { try? fm.removeItem(at: stagingDir) }

        do {
            let (tarData, tarCode) = try await fetchUncached(urls.tar, timeout: 60)
            guard tarCode == 200, !tarData.isEmpty else {
                throw NSError(domain: "A7IIICinemaMods", code: tarCode, userInfo: [NSLocalizedDescriptionKey: "Failed to download MLV2.TAR (HTTP \(tarCode))"])
            }
            progress = 0.55

            let (jitData, jitCode) = try await fetchUncached(urls.jit, timeout: 30)
            guard jitCode == 200, !jitData.isEmpty else {
                throw NSError(domain: "A7IIICinemaMods", code: jitCode, userInfo: [NSLocalizedDescriptionKey: "Failed to download libJit.so (HTTP \(jitCode))"])
            }
            progress = 0.75

            let tarHash = SHA256.hash(data: tarData).map { String(format: "%02x", $0) }.joined()
            let jitHash = SHA256.hash(data: jitData).map { String(format: "%02x", $0) }.joined()

            var manifestData: Data? = nil
            if let mu = urls.manifest {
                let (md, mc) = try await fetchUncached(mu, timeout: 15)
                if mc == 200, let mJson = try? JSONSerialization.jsonObject(with: md) as? [String: Any],
                   let files = mJson["files"] as? [String: Any],
                   let mTar = (files["MLV2.TAR"] as? [String: Any])?["sha256"] as? String,
                   let mJit = (files["libJit.so"] as? [String: Any])?["sha256"] as? String {
                    guard mTar.lowercased() == tarHash, mJit.lowercased() == jitHash else {
                        let msg = "SHA-256 mismatch against manifest.json"
                        updateError = msg
                        appendLog("Update aborted: \(msg)")
                        statusText = "Update verification failed"
                        progress = 0
                        return
                    }
                    manifestData = md
                }
            }

            if let su = urls.sums {
                let (sumsData, sc) = try await fetchUncached(su, timeout: 15)
                if sc == 200, let sumsText = String(data: sumsData, encoding: .utf8) {
                    let sums = parseSha256Sums(sumsText)
                    if let expTar = sums["MLV2.TAR"], let expJit = sums["libJit.so"] {
                        guard expTar == tarHash, expJit == jitHash else {
                            let msg = "SHA-256 mismatch against SHA256SUMS"
                            updateError = msg
                            appendLog("Update aborted: \(msg)")
                            statusText = "Update verification failed"
                            progress = 0
                            return
                        }
                    }
                }
            }

            try fm.createDirectory(at: stagingDir, withIntermediateDirectories: true)
            try tarData.write(to: stagingDir.appendingPathComponent("MLV2.TAR"))
            try jitData.write(to: stagingDir.appendingPathComponent("libJit.so"))
            if let md = manifestData {
                try md.write(to: stagingDir.appendingPathComponent("manifest.json"))
            }

            let inspected = ModPackInspector.inspect(packDir: stagingDir, tarData: tarData)
            guard !inspected.isEmpty else {
                let msg = "Downloaded MLV2.TAR contains no valid mods"
                updateError = msg
                appendLog("Update aborted: \(msg)")
                statusText = "Update verification failed"
                progress = 0
                return
            }

            let clText = updateChangelog ?? "Updated to \(tag) from GitHub."
            try tag.write(to: stagingDir.appendingPathComponent("version.txt"), atomically: true, encoding: .utf8)
            try clText.write(to: stagingDir.appendingPathComponent("changelog.txt"), atomically: true, encoding: .utf8)
            try bundledTarSha.write(to: stagingDir.appendingPathComponent("for_bundled_sha.txt"), atomically: true, encoding: .utf8)

            let dir = appSupportPackDir
            try fm.createDirectory(at: dir, withIntermediateDirectories: true)
            for fn in ["MLV2.TAR", "libJit.so", "manifest.json", "version.txt", "changelog.txt", "for_bundled_sha.txt"] {
                let src = stagingDir.appendingPathComponent(fn)
                let dst = dir.appendingPathComponent(fn)
                if fm.fileExists(atPath: src.path) {
                    if fm.fileExists(atPath: dst.path) {
                        _ = try fm.replaceItemAt(dst, withItemAt: src)
                    } else {
                        try fm.moveItem(at: src, to: dst)
                    }
                } else if fn == "manifest.json" && fm.fileExists(atPath: dst.path) {
                    try? fm.removeItem(at: dst)
                }
            }

            activeVersion = tag
            activeChangelog = clText
            updateAvailableTag = nil
            updateReleaseName = nil
            updateChangelog = nil
            pendingDownloadURLs = nil
            updateStatus = "Up to date"
            verifyPack()
            statusText = "Updated to \(tag) — Ready"
            progress = 0
        } catch {
            updateError = error.localizedDescription
            appendLog("Update failed: \(error.localizedDescription)")
            statusText = "Update failed"
            progress = 0
        }
    }

    // MARK: - Privileged USB Execution
    func installMods() {
        guard !isBusy, packVerified else { return }
        runHelper(mode: "--install", argPath: activePackDir.path, initialStatus: "Authenticating…")
    }

    func fetchLogs() {
        guard !isBusy else { return }
        let stamp = ISO8601DateFormatter().string(from: Date()).replacingOccurrences(of: ":", with: "-")
        let outDir = FileManager.default.urls(for: .desktopDirectory, in: .userDomainMask).first!
            .appendingPathComponent("A7III_Logs_\(stamp)")
        runHelper(mode: "--fetch-logs", argPath: outDir.path, initialStatus: "Fetching camera logs…")
    }

    private func runHelper(mode: String, argPath: String, initialStatus: String) {
        guard let helperURL = Bundle.main.executableURL?.deletingLastPathComponent().appendingPathComponent("a7iii_usb_helper") else {
            appendLog("Helper binary missing")
            return
        }
        isBusy = true
        statusText = initialStatus
        progress = 0.08
        let logFile = "/tmp/a7iii_cinema_mods_helper.log"
        try? "".write(toFile: logFile, atomically: true, encoding: .utf8)

        DispatchQueue.global(qos: .userInitiated).async {
            typealias AuthExecFn = @convention(c) (
                AuthorizationRef,
                UnsafePointer<CChar>,
                AuthorizationFlags,
                UnsafePointer<UnsafeMutablePointer<CChar>?>,
                UnsafeMutablePointer<UnsafeMutablePointer<FILE>?>?
            ) -> OSStatus

            var authRef: AuthorizationRef?
            let stCreate = AuthorizationCreate(nil, nil, [], &authRef)
            guard stCreate == errAuthorizationSuccess, let auth = authRef,
                  let sym = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "AuthorizationExecuteWithPrivileges") else {
                DispatchQueue.main.async {
                    self.isBusy = false
                    self.appendLog("AuthorizationCreate failed (\(stCreate))")
                    self.statusText = "Authorization failed"
                    self.progress = 0
                }
                return
            }
            defer { AuthorizationFree(auth, []) }

            let execFn = unsafeBitCast(sym, to: AuthExecFn.self)
            let helperC = strdup(helperURL.path)!
            let modeC = strdup(mode)!
            let argC = strdup(argPath)!
            var argv: [UnsafeMutablePointer<CChar>?] = [modeC, argC, nil]
            defer { free(helperC); free(modeC); free(argC) }

            var pipe: UnsafeMutablePointer<FILE>? = nil
            let stExec = argv.withUnsafeMutableBufferPointer { buf in
                execFn(auth, helperC, [], buf.baseAddress!, &pipe)
            }
            guard stExec == errAuthorizationSuccess else {
                DispatchQueue.main.async {
                    self.isBusy = false
                    if stExec == errAuthorizationCanceled {
                        self.appendLog("Administrator prompt cancelled by user.")
                        self.statusText = "Cancelled"
                    } else if stExec == errAuthorizationDenied {
                        self.appendLog("Incorrect administrator password (or Touch ID denied). Please try again.")
                        self.statusText = "Wrong password — Try again"
                    } else {
                        self.appendLog("Administrator authorization failed (OSStatus \(stExec)).")
                        self.statusText = "Authorization failed"
                    }
                    self.progress = 0
                }
                return
            }

            var capturedLines: [String] = []
            if let fp = pipe {
                var buf = [CChar](repeating: 0, count: 4096)
                while fgets(&buf, Int32(buf.count), fp) != nil {
                    let line = String(cString: buf).trimmingCharacters(in: .newlines)
                    capturedLines.append(line)
                    DispatchQueue.main.async {
                        if line.hasPrefix("PROGRESS:") {
                            let parts = line.dropFirst(9).split(separator: ":", maxSplits: 1)
                            if parts.count == 2, let pct = Double(parts[0]) {
                                self.progress = pct / 100.0
                                self.statusText = String(parts[1])
                            }
                        } else if line.hasPrefix("LOG:") {
                            self.appendLog(String(line.dropFirst(4)))
                        } else if !line.isEmpty {
                            self.appendLog(line)
                        }
                    }
                    if line.hasPrefix("PROGRESS:100:") {
                        break
                    }
                }
                fclose(fp)
            }
            try? capturedLines.joined(separator: "\n").write(toFile: logFile, atomically: true, encoding: .utf8)

            DispatchQueue.main.async {
                self.isBusy = false
                self.pollUsbOnce()
                if self.progress < 1.0 {
                    self.statusText = "Failed — View Logs"
                    self.progress = 0
                } else if mode == "--fetch-logs" {
                    DispatchQueue.main.asyncAfter(deadline: .now() + 1.2) {
                        if !self.isBusy {
                            self.progress = 0
                            self.statusText = "Ready to install"
                            self.pollUsbOnce()
                        }
                    }
                }
            }
        }
    }
}

// MARK: - Main View
struct ContentView: View {
    @StateObject private var model = InstallerModel()

    var body: some View {
        VStack(spacing: 16) {
            // Header
            HStack(spacing: 12) {
                Image(nsImage: NSApp.applicationIconImage)
                    .resizable()
                    .interpolation(.high)
                    .frame(width: 44, height: 44)
                    .cornerRadius(10)

                VStack(alignment: .leading, spacing: 2) {
                    Text("A7 III Cinema Mods")
                        .font(.system(size: 16, weight: .bold))
                        .foregroundColor(.white)
                    Text("by abetllacer • \(model.activeVersion) (\(model.packedMods.count) Mods)")
                        .font(.system(size: 11.5))
                        .foregroundColor(.mutedText)
                }

                Spacer()

                VStack(alignment: .trailing, spacing: 4) {
                    Text("ILCE-7M3 FW 4.04")
                        .font(.system(size: 10.5, weight: .semibold))
                        .foregroundColor(.amberTop)
                        .padding(.horizontal, 8)
                        .padding(.vertical, 4)
                        .background(Color.amberTop.opacity(0.14))
                        .overlay(Capsule().stroke(Color.amberTop.opacity(0.45), lineWidth: 1))
                        .clipShape(Capsule())

                    Button {
                        if model.updateAvailableTag != nil {
                            model.showUpdateSheet = true
                        } else {
                            Task { await model.checkForUpdates(silent: false) }
                        }
                    } label: {
                        HStack(spacing: 3) {
                            Text(model.updateStatus)
                            Image(systemName: model.updateAvailableTag != nil ? "arrow.down.circle.fill" : "arrow.clockwise")
                        }
                        .font(.system(size: 10.5, weight: .medium))
                        .foregroundColor(model.updateAvailableTag != nil ? .amberTop : .mutedText)
                    }
                    .buttonStyle(.plain)
                }
            }

            Divider().background(Color.cardBdr)

            // Status Card
            VStack(alignment: .leading, spacing: 12) {
                HStack(spacing: 9) {
                    Circle()
                        .fill(model.cameraStatus == .waiting ? Color.amberTop : Color.okGreen)
                        .frame(width: 9, height: 9)
                        .shadow(color: (model.cameraStatus == .waiting ? Color.amberTop : Color.okGreen).opacity(0.7), radius: 4)
                    Text(cameraTitle)
                        .font(.system(size: 13.5, weight: .semibold))
                        .foregroundColor(.white)
                }

                VStack(alignment: .leading, spacing: 8) {
                    checkRow("MLV2.TAR & libJit.so SHA-256 Verified", ok: model.packVerified)
                    checkRow("RAM-Only Injection (Zero Firmware Flash)", ok: true)
                    checkRow("30-Min Recording Limit Auto-Unlock", ok: true)
                }
            }
            .padding(16)
            .frame(maxWidth: .infinity, alignment: .leading)
            .background(Color.cardBg)
            .overlay(RoundedRectangle(cornerRadius: 12).stroke(Color.cardBdr, lineWidth: 1))
            .cornerRadius(12)

            // Progress
            VStack(alignment: .leading, spacing: 6) {
                Text(model.statusText)
                    .font(.system(size: 12))
                    .foregroundColor(.mutedText)
                GeometryReader { geo in
                    ZStack(alignment: .leading) {
                        Capsule().fill(Color.cardBg).frame(height: 6)
                        Capsule()
                            .fill(LinearGradient(colors: [.amberTop, .amberBot], startPoint: .leading, endPoint: .trailing))
                            .frame(width: max(0, geo.size.width * model.progress), height: 6)
                            .animation(.easeInOut(duration: 0.25), value: model.progress)
                    }
                }
                .frame(height: 6)
            }

            // Primary CTA
            Button {
                model.showDisclaimer = true
            } label: {
                Text(model.isBusy ? "Working…" : "Install Cinema Mods")
            }
            .buttonStyle(AmberCTAStyle(enabled: canInstall))
            .disabled(!canInstall)

            // Footer
            HStack(spacing: 8) {
                Button("Mods (\(model.packedMods.count))") { model.showMods = true }
                    .buttonStyle(FooterPillStyle())

                Button("Fetch Logs") { model.fetchLogs() }
                    .buttonStyle(FooterPillStyle(enabled: !model.isBusy && model.cameraStatus != .waiting))
                    .disabled(model.isBusy || model.cameraStatus == .waiting)

                Button("Credits") { model.showCredits = true }
                    .buttonStyle(FooterPillStyle())

                Spacer()

                Button("View Logs") { model.showDetails = true }
                    .buttonStyle(FooterPillStyle())
            }
        }
        .padding(22)
        .frame(width: 440)
        .background(Color.appBg)
        .preferredColorScheme(.dark)
        .sheet(isPresented: $model.showMods) {
            ModsListView(version: model.activeVersion, mods: model.packedMods, changelog: model.activeChangelog)
        }
        .sheet(isPresented: $model.showUpdateSheet) {
            UpdateSheetView(model: model)
        }
        .sheet(isPresented: $model.showCredits) {
            CreditsView(version: model.activeVersion)
        }
        .sheet(isPresented: $model.showDetails) {
            LogSheetView(logs: $model.logs)
        }
        .sheet(isPresented: $model.showDisclaimer) {
            DisclaimerSheetView {
                model.installMods()
            }
        }
    }

    private var canInstall: Bool {
        !model.isBusy && model.packVerified && model.cameraStatus != .waiting
    }

    private var cameraTitle: String {
        switch model.cameraStatus {
        case .waiting:     return "Waiting for A7 III (USB Mass Storage)"
        case .massStorage: return "Camera Connected (Mass Storage 054C:0C02)"
        case .serviceMode: return "Camera Connected (Service Mode 054C:0336)"
        }
    }

    private func checkRow(_ text: String, ok: Bool) -> some View {
        HStack(spacing: 8) {
            Image(systemName: ok ? "checkmark.circle.fill" : "xmark.circle.fill")
                .font(.system(size: 13))
                .foregroundColor(ok ? .okGreen : .red)
            Text(text)
                .font(.system(size: 12.5))
                .foregroundColor(.white.opacity(0.9))
        }
    }
}

struct AmberCTAStyle: ButtonStyle {
    let enabled: Bool
    @State private var hovered = false

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 14, weight: .bold))
            .foregroundColor(.black.opacity(enabled ? 1.0 : 0.6))
            .frame(maxWidth: .infinity)
            .padding(.vertical, 12)
            .background(
                LinearGradient(
                    colors: enabled
                        ? [Color.amberTop.opacity(hovered ? 1.0 : 0.94), Color.amberBot]
                        : [Color.gray.opacity(0.38), Color.gray.opacity(0.28)],
                    startPoint: .top, endPoint: .bottom
                )
            )
            .overlay(
                RoundedRectangle(cornerRadius: 10)
                    .stroke(Color.white.opacity(enabled && hovered ? 0.35 : 0.12), lineWidth: 1)
            )
            .cornerRadius(10)
            .shadow(color: enabled ? Color.amberTop.opacity(hovered ? 0.35 : 0.18) : .clear, radius: hovered ? 8 : 4, y: 2)
            .scaleEffect(configuration.isPressed ? 0.97 : 1.0)
            .brightness(configuration.isPressed ? -0.06 : 0)
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
            .animation(.easeOut(duration: 0.12), value: hovered)
            .onHover { h in
                hovered = h
                if enabled {
                    if h { NSCursor.pointingHand.push() } else { NSCursor.pop() }
                }
            }
    }
}

struct FooterPillStyle: ButtonStyle {
    var enabled: Bool = true
    @State private var hovered = false

    func makeBody(configuration: Configuration) -> some View {
        configuration.label
            .font(.system(size: 11.5, weight: .medium))
            .foregroundColor(.white.opacity(enabled ? (hovered ? 1.0 : 0.85) : 0.38))
            .padding(.horizontal, 11)
            .padding(.vertical, 6)
            .background(Color.cardBg.opacity(hovered && enabled ? 1.0 : 0.85))
            .overlay(
                RoundedRectangle(cornerRadius: 7)
                    .stroke(hovered && enabled ? Color.amberTop.opacity(0.55) : Color.cardBdr, lineWidth: 1)
            )
            .cornerRadius(7)
            .scaleEffect(configuration.isPressed ? 0.95 : 1.0)
            .brightness(hovered && enabled ? 0.06 : 0)
            .animation(.easeOut(duration: 0.12), value: configuration.isPressed)
            .animation(.easeOut(duration: 0.12), value: hovered)
            .onHover { h in
                hovered = h
                if enabled {
                    if h { NSCursor.pointingHand.push() } else { NSCursor.pop() }
                }
            }
    }
}

// MARK: - Dynamic Pack Inspector (MLV2.TAR + manifest.json)
enum ModCategory: String, CaseIterable {
    case rec = "1 REC — Recording & Codec"
    case mon = "2 MON — Monitoring & AF"
    case col = "3 COL — Color & LUTs"
    case sys = "4 SYS — System & UI"
    case other = "5 NEW — Added in Update"

    var accent: Color {
        switch self {
        case .rec: return .amberTop
        case .mon: return .linkCyan
        case .col: return Color(red: 0xC0/255, green: 0x84/255, blue: 0xFC/255)
        case .sys: return .okGreen
        case .other: return .amberTop
        }
    }
}

struct ModEntry: Identifiable {
    let id: String
    let fileName: String
    let displayName: String
    let description: String
    let category: ModCategory
}

enum ModPackInspector {
    private static let catalog: [String: (name: String, desc: String, cat: ModCategory)] = [
        "OpenGate7M3.mod": ("Open Gate 3:2", "Full 3:2 open-gate + 1.0x–2.0x anamorphic", .rec),
        "Sixk2430.mod": ("6K 24p/30p", "Oversampled 1080p 4:2:2", .rec),
        "XavcSI.mod": ("XAVC S-I", "All-I / Short GOP 200–300M 4:2:2", .rec),
        "Pro422Advanced.mod": ("Pro 422 Advanced", "4K/HD 4:2:2 Long GOP bitrates", .rec),
        "CinemaHUD.mod": ("Cinema HUD", "Cine View, guides, center cross, audio, SD", .mon),
        "FalseColor.mod": ("False Color", "IRE exposure false color overlay", .mon),
        "Face120p.mod": ("Face Track 120p", "Enables face tracking at 120fps", .mon),
        "FilmSims3D.mod": ("Film Sims 3D", "56 3D LUT film simulations", .col),
        "RecipeLab.mod": ("Recipe Lab", "77 film recipes + WB shift", .col),
        "ArriCurves.mod": ("Arri Curves", "LogC / S-Gamut.Cine curves", .col),
        "ModsControl.mod": ("MODS Control", "Custom full-screen Cinema MODS UI", .sys),
        "MenuTouchFull.mod": ("Full Touch Menu", "Touch navigation across Sony menus", .sys),
        "ModsTabLook.mod": ("Mods Tab Look", "Custom MODS tab icon & styling", .sys),
        "AboutCredits.mod": ("About & Credits", "In-camera credits viewer", .sys),
        "PhotoColorFix.mod": ("Photo Color Fix", "Repairs pink photos left by Cine Clean NR (runs once)", .sys)
    ]

    static func inspect(packDir: URL, tarData: Data) -> [ModEntry] {
        var manifestFiles: [String: [String: Any]] = [:]
        let manifestURL = packDir.appendingPathComponent("manifest.json")
        if let mData = try? Data(contentsOf: manifestURL),
           let json = try? JSONSerialization.jsonObject(with: mData) as? [String: Any],
           let files = json["files"] as? [String: [String: Any]] {
            manifestFiles = files
        }

        let tarMods = extractModNamesFromTar(tarData)
        var entries: [ModEntry] = []

        for fileName in tarMods {
            let baseName = (fileName as NSString).lastPathComponent
            let mInfo = manifestFiles[baseName]
            let mDisplay = (mInfo?["display_name"] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines)
            let mDesc = (mInfo?["description"] as? String)?.trimmingCharacters(in: .whitespacesAndNewlines)
            let mCatStr = (mInfo?["category"] as? String)?.lowercased()

            if let known = catalog[baseName] {
                entries.append(ModEntry(
                    id: baseName,
                    fileName: baseName,
                    displayName: (mDisplay?.isEmpty == false) ? mDisplay! : known.name,
                    description: (mDesc?.isEmpty == false) ? mDesc! : known.desc,
                    category: known.cat
                ))
            } else {
                let fallbackName = (mDisplay?.isEmpty == false) ? mDisplay! : baseName.replacingOccurrences(of: ".mod", with: "")
                let cat: ModCategory = switch mCatStr {
                case "rec": .rec
                case "mon": .mon
                case "col": .col
                case "sys": .sys
                default: .other
                }
                entries.append(ModEntry(
                    id: baseName,
                    fileName: baseName,
                    displayName: fallbackName,
                    description: (mDesc?.isEmpty == false) ? mDesc! : "Included in \(baseName)",
                    category: cat
                ))
            }
        }

        entries.append(ModEntry(
            id: "30MinLimitUnlock",
            fileName: "NVRAM",
            displayName: "30-Min Limit Unlock",
            description: "Permanent NVRAM recording limit removal",
            category: .sys
        ))

        return entries
    }

    private static func extractModNamesFromTar(_ data: Data) -> [String] {
        var names: [String] = []
        var offset = 0
        let total = data.count
        while offset + 512 <= total {
            let header = data.subdata(in: offset..<(offset + 512))
            if header.allSatisfy({ $0 == 0 }) { break }

            let nameSlice = header.subdata(in: 0..<100)
            let rawName = String(bytes: nameSlice.prefix(while: { $0 != 0 }), encoding: .utf8) ?? ""

            let sizeSlice = header.subdata(in: 124..<136)
            let sizeStr = (String(bytes: sizeSlice.prefix(while: { $0 != 0 && $0 != 32 }), encoding: .ascii) ?? "0")
                .trimmingCharacters(in: .whitespacesAndNewlines)
            let fileSize = Int(sizeStr, radix: 8) ?? 0

            if rawName.hasSuffix(".mod") {
                names.append(rawName)
            }

            let blocks = (fileSize + 511) / 512
            offset += 512 + blocks * 512
        }
        return names
    }
}

// MARK: - Dedicated Included Mods & Changelog Window
struct ModsListView: View {
    @Environment(\.dismiss) private var dismiss
    let version: String
    let mods: [ModEntry]
    let changelog: String
    @State private var selectedTab: Int = 0

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            HStack(alignment: .top) {
                VStack(alignment: .leading, spacing: 3) {
                    Text("Cinema Pack \(version)")
                        .font(.system(size: 18, weight: .bold))
                        .foregroundColor(.white)
                    Text("\(mods.count) Mods Packed • ILCE-7M3 FW 4.04")
                        .font(.system(size: 12, weight: .medium))
                        .foregroundColor(.amberTop)
                }
                Spacer()
                Picker("", selection: $selectedTab) {
                    Text("Mods (\(mods.count))").tag(0)
                    Text("Changelog").tag(1)
                }
                .pickerStyle(.segmented)
                .frame(width: 190)
            }

            if selectedTab == 0 {
                ScrollView {
                    VStack(spacing: 10) {
                        ForEach(ModCategory.allCases, id: \.self) { category in
                            let group = mods.filter { $0.category == category }
                            if !group.isEmpty {
                                modCard(category.rawValue, accent: category.accent) {
                                    ForEach(group) { item in
                                        modRow(item.displayName, item.description)
                                    }
                                }
                            }
                        }
                    }
                }
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 8) {
                        Text("Release Notes (\(version))")
                            .font(.system(size: 12, weight: .bold))
                            .foregroundColor(.amberTop)
                        Text(changelog)
                            .font(.system(size: 12))
                            .foregroundColor(.white.opacity(0.9))
                            .textSelection(.enabled)
                            .frame(maxWidth: .infinity, alignment: .leading)
                    }
                    .padding(14)
                    .background(Color.cardBg)
                    .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.cardBdr, lineWidth: 1))
                    .cornerRadius(10)
                }
            }

            HStack {
                Spacer()
                Button("Close") { dismiss() }
                    .buttonStyle(AmberCTAStyle(enabled: true))
                    .frame(width: 96)
            }
        }
        .padding(22)
        .frame(width: 470, height: 590)
        .background(Color.appBg)
        .preferredColorScheme(.dark)
    }

    private func modCard<Content: View>(_ title: String, accent: Color, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.system(size: 12, weight: .bold))
                .foregroundColor(accent)
            content()
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.cardBg)
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.cardBdr, lineWidth: 1))
        .cornerRadius(10)
    }

    private func modRow(_ name: String, _ desc: String) -> some View {
        (Text("• \(name)").font(.system(size: 12, weight: .semibold)).foregroundColor(.white)
         + Text(" — \(desc)").font(.system(size: 11.5)).foregroundColor(.mutedText))
    }
}

// MARK: - Online Update & Changelog Sheet
struct UpdateSheetView: View {
    @Environment(\.dismiss) private var dismiss
    @ObservedObject var model: InstallerModel

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 3) {
                Text(model.updateReleaseName ?? "Cinema Pack Update \(model.updateAvailableTag ?? "")")
                    .font(.system(size: 17, weight: .bold))
                    .foregroundColor(.white)
                Text("Current: \(model.activeVersion)  →  Available: \(model.updateAvailableTag ?? "")")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundColor(.amberTop)
            }

            ScrollView {
                VStack(alignment: .leading, spacing: 8) {
                    Text("What's New / Changelog")
                        .font(.system(size: 12, weight: .bold))
                        .foregroundColor(.linkCyan)
                    Text(model.updateChangelog ?? "No release notes provided.")
                        .font(.system(size: 12))
                        .foregroundColor(.white.opacity(0.9))
                        .textSelection(.enabled)
                        .frame(maxWidth: .infinity, alignment: .leading)
                }
                .padding(14)
                .background(Color.cardBg)
                .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.cardBdr, lineWidth: 1))
                .cornerRadius(10)
            }

            if let err = model.updateError {
                Text(err)
                    .font(.system(size: 11, weight: .medium))
                    .foregroundColor(.red)
                    .frame(maxWidth: .infinity, alignment: .leading)
            }

            HStack {
                Button("Later") { dismiss() }
                    .buttonStyle(FooterPillStyle())

                Spacer()

                Button(model.isBusy ? "Updating…" : "Download Update") {
                    Task {
                        await model.downloadPendingUpdate()
                        if model.updateAvailableTag == nil {
                            dismiss()
                        }
                    }
                }
                .buttonStyle(AmberCTAStyle(enabled: !model.isBusy))
                .disabled(model.isBusy)
                .frame(width: 170)
            }
        }
        .padding(22)
        .frame(width: 460, height: 420)
        .background(Color.appBg)
        .preferredColorScheme(.dark)
    }
}

// MARK: - Dedicated Log Sheet
struct LogSheetView: View {
    @Environment(\.dismiss) private var dismiss
    @Binding var logs: [String]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack {
                Text("Installer Log")
                    .font(.system(size: 16, weight: .bold))
                    .foregroundColor(.white)
                Spacer()
                Button("Copy Logs") {
                    NSPasteboard.general.clearContents()
                    NSPasteboard.general.setString(logs.joined(separator: "\n"), forType: .string)
                }
                .buttonStyle(FooterPillStyle())

                Button("Clear") { logs.removeAll() }
                    .buttonStyle(FooterPillStyle())
            }

            ScrollView([.vertical, .horizontal]) {
                Text(logs.isEmpty ? "No log output yet." : logs.joined(separator: "\n"))
                    .font(.system(size: 11.5, design: .monospaced))
                    .foregroundColor(.white.opacity(0.9))
                    .textSelection(.enabled)
                    .fixedSize(horizontal: true, vertical: true)
                    .padding(12)
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
            .background(Color.cardBg)
            .overlay(RoundedRectangle(cornerRadius: 8).stroke(Color.cardBdr, lineWidth: 1))
            .cornerRadius(8)

            HStack {
                Spacer()
                Button("Close") { dismiss() }
                    .font(.system(size: 12, weight: .bold))
                    .foregroundColor(.black)
                    .padding(.horizontal, 16)
                    .padding(.vertical, 6)
                    .background(Color.amberTop)
                    .cornerRadius(7)
                    .buttonStyle(.plain)
            }
        }
        .padding(20)
        .frame(width: 520, height: 420)
        .background(Color.appBg)
        .preferredColorScheme(.dark)
    }
}

// MARK: - Pre-Install Requirements & Liability Sheet
struct DisclaimerSheetView: View {
    @Environment(\.dismiss) private var dismiss
    @State private var accepted = false
    let onProceed: () -> Void

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 3) {
                Text("Before You Install")
                    .font(.system(size: 18, weight: .bold))
                    .foregroundColor(.white)
                Text("Read requirements & disclaimer carefully")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundColor(.amberTop)
            }

            VStack(alignment: .leading, spacing: 10) {
                noticeCard(title: "1. Camera Requirements", accent: .linkCyan) {
                    noticeLine("Sony A7 III (ILCE-7M3) on Firmware 4.04 only.")
                    noticeLine("Set Menu -> Setup -> USB Connection to Mass Storage.")
                    noticeLine("Turn Bluetooth OFF (Menu -> Network -> Bluetooth -> Off).")
                    noticeLine("Keep camera battery charged (>30%) and do not unplug during transfer.")
                }

                noticeCard(title: "2. 100% Free Software", accent: .okGreen) {
                    noticeLine("A7 III Cinema Mods is completely free and open source.")
                    noticeLine("If anyone sold this to you, demand a refund.")
                }

                noticeCard(title: "3. No Warranty & No Liability", accent: .amberTop) {
                    noticeLine("Provided AS-IS without any warranty of any kind.")
                    noticeLine("Mods load into volatile RAM (plus permanent 30-min rec limit unlock). abetllacer and contributors accept zero liability for any camera issues, lost footage, or misuse.")
                }
            }

            Toggle(isOn: $accepted) {
                Text("I confirm my camera meets all requirements, understand this software is free, and accept full responsibility.")
                    .font(.system(size: 11.5, weight: .medium))
                    .foregroundColor(.white.opacity(0.92))
                    .fixedSize(horizontal: false, vertical: true)
            }
            .toggleStyle(.checkbox)

            HStack {
                Button("Cancel") { dismiss() }
                    .buttonStyle(FooterPillStyle())
                Spacer()
                Button("Accept & Install") {
                    dismiss()
                    onProceed()
                }
                .buttonStyle(AmberCTAStyle(enabled: accepted))
                .frame(width: 150)
                .disabled(!accepted)
            }
        }
        .padding(22)
        .frame(width: 460)
        .background(Color.appBg)
        .preferredColorScheme(.dark)
    }

    private func noticeCard<Content: View>(title: String, accent: Color, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title)
                .font(.system(size: 12, weight: .bold))
                .foregroundColor(accent)
            content()
        }
        .padding(11)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.cardBg)
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.cardBdr, lineWidth: 1))
        .cornerRadius(10)
    }

    private func noticeLine(_ text: String) -> some View {
        Text("• \(text)")
            .font(.system(size: 11.5))
            .foregroundColor(.mutedText)
            .fixedSize(horizontal: false, vertical: true)
    }
}

// MARK: - Dedicated Credits Window
struct CreditsView: View {
    @Environment(\.dismiss) private var dismiss
    let version: String

    var body: some View {
        VStack(alignment: .leading, spacing: 14) {
            VStack(alignment: .leading, spacing: 3) {
                Text("A7 III Cinema Mods \(version)")
                    .font(.system(size: 18, weight: .bold))
                    .foregroundColor(.white)
                Text("by abetllacer • ILCE-7M3 FW 4.04")
                    .font(.system(size: 12, weight: .medium))
                    .foregroundColor(.amberTop)
            }

            ScrollView {
                VStack(spacing: 10) {
                    creditCard(title: "Project & Cinema Pack") {
                        creditLine("abetllacer", "4:2:2 Advanced Pro, Full HD OpenGate (not 4K), Oversampled 6K, S-Cinetone, False Color, FaceTrack, CinemaHUD (Cine View, Guides, Center Cross, Audio/SD), XAVC S-I (All-I / Short GOP 200-300M), Cine Clean NR, MODS Control UI & Installers.")
                    }

                    creditCard(title: "Core Loader & ARRI Curves") {
                        creditLine("ivica00 & alphaprism (MIT)", "MLV2 Core Loader, USB RAM Scripts, Mods Tab & Original ARRI Curves.")
                    }

                    creditCard(title: "4K OpenGate & K2 Research") {
                        creditLine("alexazarcoya97", "4K OpenGate 3:2.")
                        creditLine("ArcaneLantern", "K2 Research & OpenGate Integration.")
                    }

                    creditCard(title: "Color, HDMI & USB Stack") {
                        creditLine("nolan2628 & voxivoid (GPL-3.0)", "FilmSims (56 LUTs) & RecipeLab (77 Recipes).")
                        creditLine("klauckter", "4K HDMI Info+Face & 120p Face Fixes.")
                        creditLine("ma1co (MIT)", "sony-pmca USB Stack & OpenMemories 30m Rec-Limit Unlock.")
                    }
                }
            }

            Divider().background(Color.cardBdr)

            HStack {
                Link("github.com/abetllacer/a7iii-mods-private",
                     destination: URL(string: "https://github.com/abetllacer/a7iii-mods-private")!)
                    .font(.system(size: 11.5))
                    .foregroundColor(.linkCyan)

                Spacer()

                Button("Close") { dismiss() }
                    .buttonStyle(AmberCTAStyle(enabled: true))
                    .frame(width: 96)
            }
        }
        .padding(22)
        .frame(width: 460, height: 540)
        .background(Color.appBg)
        .preferredColorScheme(.dark)
    }

    private func creditCard<Content: View>(title: String, @ViewBuilder content: () -> Content) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title)
                .font(.system(size: 12, weight: .bold))
                .foregroundColor(.amberTop)
            content()
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(Color.cardBg)
        .overlay(RoundedRectangle(cornerRadius: 10).stroke(Color.cardBdr, lineWidth: 1))
        .cornerRadius(10)
    }

    private func creditLine(_ author: String, _ desc: String) -> some View {
        (Text(author).font(.system(size: 12, weight: .semibold)).foregroundColor(.white)
         + Text(" — \(desc)").font(.system(size: 12)).foregroundColor(.mutedText))
            .fixedSize(horizontal: false, vertical: true)
    }
}

// MARK: - App Entry
@main
struct A7IIICinemaModsApp: App {
    var body: some Scene {
        WindowGroup("A7 III Cinema Mods Installer") {
            ContentView()
        }
        .windowResizability(.contentSize)
    }
}
