import SwiftUI
import AVKit
import ForgeBrand
import ForgeLearn

/// A training program on My training: its preview picture, name, summary and size.
struct FolderCard: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let folder: CourseFolder
    /// How many of its courses this learner has finished.
    let finished: Int

    @State private var poster: URL?

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ZStack(alignment: .bottomLeading) {
                theme.charcoal
                if let poster {
                    AsyncImage(url: poster) { image in image.resizable().scaledToFill() } placeholder: { Color.clear }
                }
                if folder.trailerKind == "video" {
                    Label("Preview", systemImage: "play.fill")
                        .font(BrandFont.caption)
                        .foregroundStyle(.white)
                        .padding(.horizontal, BrandMetric.space2)
                        .padding(.vertical, 4)
                        .background(.black.opacity(0.55), in: Capsule())
                        .padding(BrandMetric.space2)
                }
            }
            .frame(height: 140)
            .clipped()
            .accessibilityHidden(true)

            VStack(alignment: .leading, spacing: BrandMetric.space1) {
                Text(folder.title).font(BrandFont.sectionTitle).foregroundStyle(theme.ink)
                Text(folder.summary).font(BrandFont.small).foregroundStyle(theme.ink2).lineLimit(3)
                Text(details).font(BrandFont.caption).foregroundStyle(theme.muted)
            }
            .padding(BrandMetric.space3)
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(theme.surface)
        .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusLg))
        .overlay(RoundedRectangle(cornerRadius: BrandMetric.radiusLg).stroke(theme.line))
        .accessibilityElement(children: .combine)
        .task {
            // The poster, or the trailer itself when the author used a still picture.
            let ref = folder.posterRef.isEmpty && folder.trailerKind == "image" ? folder.trailerRef : folder.posterRef
            poster = try? await app.assets.url(for: ref)
        }
    }

    private var details: String {
        var parts = ["\(folder.courses.count) course\(folder.courses.count == 1 ? "" : "s")"]
        if let minutes = folder.totalMinutes { parts.append(Self.duration(minutes)) }
        if finished > 0 { parts.append("\(finished) done") }
        return parts.joined(separator: " · ")
    }

    static func duration(_ minutes: Int) -> String {
        minutes < 60 ? "\(minutes) min" : (minutes % 60 == 0 ? "\(minutes / 60) h" : "\(minutes / 60) h \(minutes % 60) min")
    }
}

/// One training program: the preview video, what to know before starting, and its
/// courses in teaching order with each one's progress. The iPad version of the web
/// folder page (apps/learner/src/app/pages/folders/course-folder.component.ts).
struct CourseFolderView: View {
    @Environment(AppModel.self) private var app
    @Environment(\.forgeTheme) private var theme
    let folder: CourseFolder
    let enrollments: [MyEnrollment]
    let catalog: [String: CatalogCourse]

    @State private var trailer: AVPlayer?

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: BrandMetric.space4) {
                if let trailer {
                    VideoPlayer(player: trailer)
                        .aspectRatio(16 / 9, contentMode: .fit)
                        .clipShape(RoundedRectangle(cornerRadius: BrandMetric.radiusLg))
                        .onDisappear { trailer.pause() }
                        .accessibilityLabel("Preview video for \(folder.title)")
                }
                Text(folder.summary).font(BrandFont.body).foregroundStyle(theme.ink2)
                if !folder.introPoints.isEmpty {
                    VStack(alignment: .leading, spacing: BrandMetric.space2) {
                        Text("Before you start").font(BrandFont.sectionTitle).foregroundStyle(theme.ink).accessibilityAddTraits(.isHeader)
                        ForEach(folder.introPoints, id: \.self) { point in
                            HStack(alignment: .firstTextBaseline, spacing: BrandMetric.space2) {
                                Circle().fill(theme.ember).frame(width: 7, height: 7).accessibilityHidden(true)
                                Text(point).font(BrandFont.body).foregroundStyle(theme.ink)
                            }
                        }
                    }
                    .frame(maxWidth: .infinity, alignment: .leading)
                    .forgeCard()
                }
                // One Continue button: the first course in order that isn't finished.
                if let next = folder.courses.first(where: { enrollment($0.courseId)?.completedAt == nil }) {
                    NavigationLink(value: next.courseId) {
                        Label(enrollment(next.courseId) == nil ? "Start: \(title(next))" : "Continue: \(title(next))", systemImage: "play.fill")
                            .frame(maxWidth: .infinity)
                    }
                    .buttonStyle(.forgePrimary)
                }
                VStack(spacing: BrandMetric.space3) {
                    ForEach(Array(folder.courses.enumerated()), id: \.element.id) { index, entry in
                        NavigationLink(value: entry.courseId) { row(entry, number: index + 1) }
                            .buttonStyle(.plain)
                    }
                }
            }
            .padding(BrandMetric.space4)
            .frame(maxWidth: 920)
            .frame(maxWidth: .infinity)
        }
        .background(theme.cream.ignoresSafeArea())
        .navigationTitle(folder.title)
        .task {
            guard folder.trailerKind == "video", let url = try? await app.assets.url(for: folder.trailerRef) else { return }
            trailer = AVPlayer(url: url)
        }
    }

    private func enrollment(_ courseId: String) -> MyEnrollment? {
        enrollments.first { $0.courseId == courseId }
    }

    private func title(_ entry: CourseFolder.Entry) -> String {
        enrollment(entry.courseId)?.course.title ?? catalog[entry.courseId]?.title ?? "Course"
    }

    private func row(_ entry: CourseFolder.Entry, number: Int) -> some View {
        let mine = enrollment(entry.courseId)
        return VStack(alignment: .leading, spacing: BrandMetric.space2) {
            HStack(alignment: .firstTextBaseline) {
                Text("\(number). \(title(entry))").font(BrandFont.bodyMedium).foregroundStyle(theme.ink)
                Spacer()
                if mine?.completedAt != nil {
                    Image(systemName: "checkmark.seal.fill").foregroundStyle(theme.success).accessibilityLabel("Completed")
                }
            }
            if !entry.note.isEmpty {
                Text(entry.note).font(BrandFont.small).foregroundStyle(theme.ink2)
            }
            HStack(spacing: BrandMetric.space2) {
                if let minutes = entry.minutes { Tag(text: FolderCard.duration(minutes), color: theme.muted) }
                if mine?.assigned == true { Tag(text: "Assigned", color: theme.ember) }
                if let due = mine?.dueDate, mine?.completedAt == nil {
                    Tag(text: "Due \(due.formatted(date: .abbreviated, time: .omitted))", color: due < .now ? theme.danger : theme.ink2)
                }
            }
            if let mine {
                HStack {
                    ProgressBar(value: Double(mine.progressPct) / 100)
                    Text("\(mine.progressPct)%").font(BrandFont.caption).foregroundStyle(theme.muted).monospacedDigit()
                }
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .forgeCard()
    }
}

/// A small outlined label: "25 min", "Assigned", "Due Jan 4".
struct Tag: View {
    let text: String
    let color: Color

    var body: some View {
        Text(text)
            .font(BrandFont.caption)
            .foregroundStyle(color)
            .padding(.horizontal, 8)
            .padding(.vertical, 3)
            .overlay(Capsule().stroke(color.opacity(0.5)))
    }
}
