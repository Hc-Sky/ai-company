// Découpe des vidéos de plateau tournant en photos pour la reconstruction (scan3d/reconstruire.swift), sur le Mac, sans ffmpeg.
//
// Usage : swift scan3d/video-vers-photos.swift <dossier de sortie> <video1> [video2 …] [--par-tour 30]
//   Une vidéo = un tour du plateau à une hauteur (bas, milieu, haut), dans cet ordre.
//   --par-tour : nombre de photos tirées de chaque vidéo (30 par défaut, soit un cran de 12° pour un tour).
// Pour chaque photo, trois images voisines sont comparées et la plus nette est gardée (contre le flou de bougé).
// Les photos sont nommées t1_001.jpg, t1_002.jpg… dans l'ordre du tour, ce qu'attend reconstruire.swift par défaut.
import AVFoundation
import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers

func quitter(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(2)
}

var args = Array(CommandLine.arguments.dropFirst())
func option(_ nom: String) -> String? {
    guard let i = args.firstIndex(of: nom), i + 1 < args.count else { return nil }
    let valeur = args[i + 1]; args.removeSubrange(i...(i + 1)); return valeur
}
let parTour = Int(option("--par-tour") ?? "30") ?? 30
guard args.count >= 2, parTour >= 8 else {
    quitter("Usage : swift scan3d/video-vers-photos.swift <dossier de sortie> <video1> [video2 …] [--par-tour 30]")
}
let sortie = URL(fileURLWithPath: args[0], isDirectory: true)
let videos = args.dropFirst().map { URL(fileURLWithPath: $0) }
try? FileManager.default.createDirectory(at: sortie, withIntermediateDirectories: true)

/// Netteté : variance du laplacien sur une version réduite en niveaux de gris (plus c'est grand, plus c'est net).
func nettete(_ image: CGImage) -> Double {
    let l = 320, h = max(1, image.height * 320 / max(1, image.width))
    var pixels = [UInt8](repeating: 0, count: l * h)
    let ok = pixels.withUnsafeMutableBytes { tampon -> Bool in
        guard let ctx = CGContext(data: tampon.baseAddress, width: l, height: h, bitsPerComponent: 8, bytesPerRow: l,
                                  space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return false }
        ctx.interpolationQuality = .medium
        ctx.draw(image, in: CGRect(x: 0, y: 0, width: l, height: h))
        return true
    }
    guard ok, l > 2, h > 2 else { return 0 }
    var somme = 0.0, carres = 0.0, n = 0.0
    for y in 1..<(h - 1) {
        for x in 1..<(l - 1) {
            let i = y * l + x
            let v = 4 * Double(pixels[i]) - Double(pixels[i - 1]) - Double(pixels[i + 1]) - Double(pixels[i - l]) - Double(pixels[i + l])
            somme += v; carres += v * v; n += 1
        }
    }
    let moyenne = somme / n
    return carres / n - moyenne * moyenne
}

func ecrire(_ image: CGImage, _ url: URL) {
    guard let dest = CGImageDestinationCreateWithURL(url as CFURL, UTType.jpeg.identifier as CFString, 1, nil) else {
        quitter("Écriture impossible : \(url.path)")
    }
    CGImageDestinationAddImage(dest, image, [kCGImageDestinationLossyCompressionQuality: 0.95] as CFDictionary)
    guard CGImageDestinationFinalize(dest) else { quitter("Écriture impossible : \(url.path)") }
}

var total = 0
for (n, video) in videos.enumerated() {
    guard FileManager.default.fileExists(atPath: video.path) else { quitter("Vidéo introuvable : \(video.path)") }
    let asset = AVURLAsset(url: video)
    let duree = CMTimeGetSeconds(asset.duration)
    guard duree.isFinite, duree > 2 else { quitter("Vidéo trop courte ou illisible : \(video.lastPathComponent)") }
    let generateur = AVAssetImageGenerator(asset: asset)
    generateur.appliesPreferredTrackTransform = true          // vidéos d'iPhone tournées : remettre à l'endroit
    let tolerance = CMTime(seconds: 0.02, preferredTimescale: 600)
    generateur.requestedTimeToleranceBefore = tolerance
    generateur.requestedTimeToleranceAfter = tolerance

    let pas = duree / Double(parTour)
    var notes: [Double] = []
    for k in 0..<parTour {
        let centre = (Double(k) + 0.5) * pas
        var meilleure: (CGImage, Double)?
        for decalage in [-pas / 4, 0, pas / 4] {
            let t = min(max(0, centre + decalage), duree - 0.05)
            guard let image = try? generateur.copyCGImage(at: CMTime(seconds: t, preferredTimescale: 600), actualTime: nil) else { continue }
            let note = nettete(image)
            if meilleure == nil || note > meilleure!.1 { meilleure = (image, note) }
        }
        guard let (image, note) = meilleure else { quitter("Image illisible à \(String(format: "%.1f", centre)) s dans \(video.lastPathComponent)") }
        ecrire(image, sortie.appendingPathComponent(String(format: "t%d_%03d.jpg", n + 1, k + 1)))
        notes.append(note)
        total += 1
    }
    let triees = notes.sorted()
    let mediane = triees[triees.count / 2]
    let floues = notes.filter { $0 < mediane * 0.35 }.count
    print(String(format: "Tour %d · %@ · %.0f s · %d photos", n + 1, video.lastPathComponent, duree, parTour)
          + (floues > 0 ? " · \(floues) nettement plus floues que les autres : tourner plus lentement ou éclairer davantage" : ""))
}
print("\(total) photos dans \(sortie.path)")
