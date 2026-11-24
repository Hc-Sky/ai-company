// Reconstruction 3D d'un objet à partir d'une série de photos (Object Capture d'Apple, RealityKit), entièrement sur le Mac.
//
// Usage : swift scan3d/reconstruire.swift <dossier de photos> <sortie> [--detail preview|reduced|medium|full|raw] [--sans-masque] [--ordre libre]
//   <sortie> en .usdz : un fichier (Aperçu, Quick Look, Reality Composer) ; sinon un dossier : OBJ + MTL + textures (Blender).
//   --detail      : medium par défaut (bon compromis pour le web) ; full ou raw pour les rendus Blender.
//   --sans-masque : garde le fond et le plateau tournant (par défaut, Object Capture isole l'objet).
//   --ordre libre : photos prises sans ordre ; par défaut, suite d'un plateau tournant (ordre des fichiers).
// Rien n'est envoyé en ligne. Voir docs : « Cahier des charges — prise de vue 3D des plateaux ».
import Foundation
import RealityKit

func quitter(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(2)
}

var args = Array(CommandLine.arguments.dropFirst())
func option(_ nom: String) -> String? {
    guard let i = args.firstIndex(of: nom), i + 1 < args.count else { return nil }
    let valeur = args[i + 1]; args.removeSubrange(i...(i + 1)); return valeur
}
func drapeau(_ nom: String) -> Bool {
    guard let i = args.firstIndex(of: nom) else { return false }
    args.remove(at: i); return true
}

let detailTexte = option("--detail") ?? "medium"
let ordreLibre = option("--ordre") == "libre"
let sansMasque = drapeau("--sans-masque")
guard args.count == 2 else {
    quitter("Usage : swift scan3d/reconstruire.swift <dossier de photos> <sortie.usdz | dossier OBJ> [--detail medium] [--sans-masque] [--ordre libre]")
}
guard PhotogrammetrySession.isSupported else { quitter("Ce Mac ne prend pas en charge Object Capture.") }

let entree = URL(fileURLWithPath: args[0], isDirectory: true)
let sortie = URL(fileURLWithPath: args[1])
var estDossier: ObjCBool = false
guard FileManager.default.fileExists(atPath: entree.path, isDirectory: &estDossier), estDossier.boolValue else {
    quitter("Dossier de photos introuvable : \(entree.path)")
}
let photos = (try? FileManager.default.contentsOfDirectory(atPath: entree.path))?
    .filter { ["jpg", "jpeg", "heic", "png", "tif", "tiff", "dng"].contains(($0 as NSString).pathExtension.lowercased()) } ?? []
guard photos.count >= 20 else { quitter("Seulement \(photos.count) photos : il en faut au moins 20 (80 conseillées).") }

let details: [String: PhotogrammetrySession.Request.Detail] = ["preview": .preview, "reduced": .reduced, "medium": .medium, "full": .full, "raw": .raw]
guard let detail = details[detailTexte] else { quitter("Niveau de détail inconnu : \(detailTexte)") }

if sortie.pathExtension.lowercased() != "usdz" {
    try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)
}

var config = PhotogrammetrySession.Configuration()
config.sampleOrdering = ordreLibre ? .unordered : .sequential
config.featureSensitivity = .high          // aliments souvent peu texturés
config.isObjectMaskingEnabled = !sansMasque

print("\(photos.count) photos · détail \(detailTexte) · \(ordreLibre ? "ordre libre" : "plateau tournant") · \(sansMasque ? "fond gardé" : "objet isolé")")
let session: PhotogrammetrySession
do { session = try PhotogrammetrySession(input: entree, configuration: config) }
catch { quitter("Session impossible : \(error.localizedDescription)") }

let debut = Date()
Task {
    do {
        for try await message in session.outputs {
            switch message {
            case .requestProgress(_, let part):
                print(String(format: "\rAvancement : %3.0f %%", part * 100), terminator: ""); fflush(stdout)
            case .requestComplete(_, .modelFile(let url)):
                print(String(format: "\nModèle écrit en %.0f s : %@", Date().timeIntervalSince(debut), url.path))
            case .requestError(_, let erreur):
                quitter("\nÉchec de la reconstruction : \(erreur.localizedDescription)")
            case .invalidSample(let id, let raison):
                print("\nPhoto \(id) écartée : \(raison)")
            case .skippedSample(let id):
                print("\nPhoto \(id) ignorée (illisible)")
            case .processingComplete:
                exit(0)
            case .processingCancelled:
                quitter("\nReconstruction annulée.")
            default:
                break
            }
        }
    } catch { quitter("\nErreur : \(error.localizedDescription)") }
}

do { try session.process(requests: [.modelFile(url: sortie, detail: detail)]) }
catch { quitter("Demande refusée : \(error.localizedDescription)") }
RunLoop.main.run()
