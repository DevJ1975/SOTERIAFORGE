import SwiftUI

struct SignedInView: View {
    @Environment(AppModel.self) private var model
    let name: String
    let role: String
    let organization: String

    var body: some View {
        NavigationStack {
            CoreCheckView()
                .navigationTitle("Forge Immersive")
                .toolbar {
                    ToolbarItem {
                        Menu("\(name) (\(role))") {
                            Text(organization)
                            Button("Sign out") { Task { await model.signOut() } }
                        }
                    }
                }
        }
    }
}
