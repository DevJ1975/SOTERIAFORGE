import SwiftUI
import PhotosUI
import ForgeAPI
import ForgeBrand
import ForgeLearn

/// The learner's picture: their photo, the preset they picked, or their initials.
struct AvatarImage: View {
    @Environment(\.forgeTheme) private var theme
    let me: Me
    var size: CGFloat = 52

    var body: some View {
        Group {
            if me.member.avatar == "photo", let link = me.avatarUrl.flatMap(URL.init(string:)) {
                AsyncImage(url: link) { image in
                    image.resizable().scaledToFill()
                } placeholder: {
                    initials
                }
            } else if let preset = AvatarPreset.from(me.member.avatar) {
                Image("avatar-\(preset.slug)").resizable().scaledToFit()
            } else {
                initials
            }
        }
        .frame(width: size, height: size)
        .clipShape(Circle())
        .overlay(Circle().stroke(theme.line))
        .accessibilityHidden(true)
    }

    private var initials: some View {
        let name = me.member.displayName ?? me.member.username ?? "?"
        let letters = name.split(separator: " ").prefix(2).compactMap(\.first).map(String.init).joined().uppercased()
        return ZStack {
            theme.emberGradient
            Text(letters.isEmpty ? "?" : letters)
                .font(.system(size: size * 0.38, weight: .bold))
                .foregroundStyle(.white)
        }
    }
}

/// Account > Profile picture: pick a preset, upload a photo, or go back to initials.
/// Same choices as the web Profile page (apps/learner/src/app/pages/profile.component.ts).
struct AvatarSection: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let me: Me

    @State private var photo: PhotosPickerItem?
    @State private var working = false
    @State private var message: String?
    @State private var failed = false

    var body: some View {
        Section {
            ForEach(["person", "icon"], id: \.self) { kind in
                LazyVGrid(columns: [GridItem(.adaptive(minimum: 72), spacing: BrandMetric.space2)], spacing: BrandMetric.space2) {
                    ForEach(AvatarPreset.all.filter { $0.kind == kind }) { preset in
                        let chosen = me.member.avatar == "preset:\(preset.slug)"
                        Button {
                            Task { await choose(preset) }
                        } label: {
                            Image("avatar-\(preset.slug)")
                                .resizable()
                                .scaledToFit()
                                .frame(width: 64, height: 64)
                                .clipShape(Circle())
                                .overlay(Circle().stroke(chosen ? theme.ember : Color.clear, lineWidth: 3))
                        }
                        .buttonStyle(.plain)
                        .accessibilityLabel(preset.label)
                        .accessibilityAddTraits(chosen ? .isSelected : [])
                    }
                }
                .padding(.vertical, BrandMetric.space1)
            }
            PhotosPicker(selection: $photo, matching: .images) {
                Label(me.member.avatar == "photo" ? "Change photo" : "Upload a photo", systemImage: "photo")
            }
            if !(me.member.avatar ?? "").isEmpty {
                Button("Use my initials instead") { Task { await clear() } }
            }
            if let message {
                Text(message).font(BrandFont.small).foregroundStyle(failed ? theme.danger : theme.ink2)
            }
        } header: {
            Text("Profile picture")
        } footer: {
            Text("Your picture shows to your instructor and crew. Photos are cropped to a square and kept small.")
        }
        .disabled(working)
        .onChange(of: photo) { _, item in
            guard let item else { return }
            Task { await upload(item) }
        }
    }

    private func choose(_ preset: AvatarPreset) async {
        await run("\(preset.label) is your new picture.") { try await app.learn.choosePreset(preset.slug) }
    }

    private func clear() async {
        await run("Back to your initials.") { try await app.learn.clearAvatar() }
    }

    private func upload(_ item: PhotosPickerItem) async {
        defer { photo = nil }
        guard let data = try? await item.loadTransferable(type: Data.self), let jpeg = Self.squareJPEG(data) else {
            failed = true
            message = "That picture couldn't be read. Try another one."
            return
        }
        await run("Your photo is your new picture.") { try await app.learn.uploadPhoto(jpeg) }
    }

    private func run(_ done: String, _ work: () async throws -> AvatarState) async {
        working = true
        defer { working = false }
        do {
            app.updateAvatar(try await work())
            failed = false
            message = done
        } catch {
            failed = true
            message = (error as? APIError)?.message ?? "Your picture couldn't be changed. Try again."
        }
    }

    /// Centre-crop to a square and shrink to 512 px, like the web does before upload:
    /// tens of KB instead of megabytes, well under the server's 512 KB limit.
    static func squareJPEG(_ data: Data) -> Data? {
        guard let image = UIImage(data: data) else { return nil }
        let side = min(image.size.width, image.size.height)
        guard side > 0 else { return nil }
        let target = CGSize(width: 512, height: 512)
        let scale = 512 / side
        let drawn = CGSize(width: image.size.width * scale, height: image.size.height * scale)
        let format = UIGraphicsImageRendererFormat()
        format.scale = 1
        let square = UIGraphicsImageRenderer(size: target, format: format).image { _ in
            image.draw(in: CGRect(x: (512 - drawn.width) / 2, y: (512 - drawn.height) / 2, width: drawn.width, height: drawn.height))
        }
        return square.jpegData(compressionQuality: 0.82)
    }
}
