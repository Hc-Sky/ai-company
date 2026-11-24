// Disque gradué A4 à imprimer : remplace le plateau tournant pour un premier essai (on tourne l'assiette d'un repère entre deux photos).
// Anneau extérieur : 24 repères tous les 15° (ingrédient seul) ; anneau intérieur : 36 repères tous les 10° (plateau entier).
// Usage : swift scan3d/disque-gradue.swift <sortie.pdf>   — imprimer à 100 % (« taille réelle »), puis vérifier la règle de 5 cm.
import AppKit
import CoreGraphics

guard CommandLine.arguments.count == 2 else { print("Usage : swift scan3d/disque-gradue.swift <sortie.pdf>"); exit(2) }
let mm: CGFloat = 72 / 25.4
var page = CGRect(x: 0, y: 0, width: 210 * mm, height: 297 * mm)
guard let ctx = CGContext(URL(fileURLWithPath: CommandLine.arguments[1]) as CFURL, mediaBox: &page, nil) else { exit(1) }
ctx.beginPDFPage(nil)
NSGraphicsContext.current = NSGraphicsContext(cgContext: ctx, flipped: false)

func texte(_ s: String, _ x: CGFloat, _ y: CGFloat, taille: CGFloat, gras: Bool = false, centre: Bool = true) {
    let police = gras ? NSFont.boldSystemFont(ofSize: taille) : NSFont.systemFont(ofSize: taille)
    let attr = NSAttributedString(string: s, attributes: [.font: police, .foregroundColor: NSColor.black])
    let w = attr.size().width
    attr.draw(at: CGPoint(x: centre ? x - w / 2 : x, y: y - taille / 3))
}

let c = CGPoint(x: page.midX, y: 148 * mm)
let rExt: CGFloat = 95 * mm, rInt: CGFloat = 70 * mm
ctx.setStrokeColor(NSColor.black.cgColor)

// Cercles de référence et croix du centre
for r in [rExt, rInt, 4 * mm] {
    ctx.setLineWidth(r == 4 * mm ? 0.8 : 0.6)
    ctx.strokeEllipse(in: CGRect(x: c.x - r, y: c.y - r, width: 2 * r, height: 2 * r))
}
ctx.setLineWidth(0.4)
ctx.move(to: CGPoint(x: c.x - 12 * mm, y: c.y)); ctx.addLine(to: CGPoint(x: c.x + 12 * mm, y: c.y))
ctx.move(to: CGPoint(x: c.x, y: c.y - 12 * mm)); ctx.addLine(to: CGPoint(x: c.x, y: c.y + 12 * mm)); ctx.strokePath()

func point(_ r: CGFloat, _ deg: CGFloat) -> CGPoint {
    let a = (90 - deg) * .pi / 180            // 0° en haut, sens des aiguilles d'une montre
    return CGPoint(x: c.x + r * cos(a), y: c.y + r * sin(a))
}

// Anneau extérieur : 24 repères (15°), numérotés
for i in 0..<24 {
    let deg = CGFloat(i) * 15, fort = i % 6 == 0
    ctx.setLineWidth(fort ? 1.6 : 0.9)
    ctx.move(to: point(rExt, deg)); ctx.addLine(to: point(rExt - (fort ? 12 : 8) * mm, deg)); ctx.strokePath()
    let p = point(rExt - 17 * mm, deg)
    texte("\(i + 1)", p.x, p.y, taille: fort ? 11 : 9, gras: fort)
}
// Anneau intérieur : 36 repères (10°)
for i in 0..<36 {
    let deg = CGFloat(i) * 10, fort = i % 9 == 0
    ctx.setLineWidth(fort ? 1.2 : 0.6)
    ctx.move(to: point(rInt, deg)); ctx.addLine(to: point(rInt - (fort ? 7 : 4) * mm, deg)); ctx.strokePath()
    if i % 3 == 0 { let p = point(rInt - 11 * mm, deg); texte("\(i + 1)", p.x, p.y, taille: 7) }
}
// Flèche du sens de rotation
ctx.setLineWidth(1)
ctx.addArc(center: c, radius: rExt + 5 * mm, startAngle: .pi / 2 - 0.25, endAngle: .pi / 2 - 0.55, clockwise: true); ctx.strokePath()
texte("sens de rotation", point(rExt + 9 * mm, 22).x, point(rExt + 9 * mm, 22).y, taille: 8, centre: false)

// En-tête, mode d'emploi et règle de contrôle
texte("Disque gradué · prise de vue 3D", page.midX, 282 * mm, taille: 15, gras: true)
texte("Extérieur : 24 repères tous les 15° (ingrédient seul) · Intérieur : 36 repères tous les 10° (plateau entier)", page.midX, 274 * mm, taille: 8.5)
let consignes = [
    "1. Poser le disque sous l'assiette, centre sous l'objet. Repère 1 face à l'appareil.",
    "2. Une photo, puis tourner l'assiette jusqu'au repère suivant, toujours dans le même sens.",
    "3. Un tour complet par hauteur (rasant, 30°, 60°), puis les vues du dessus.",
]
for (i, l) in consignes.enumerated() { texte(l, 20 * mm, (36 - CGFloat(i) * 6) * mm, taille: 9, centre: false) }
ctx.setLineWidth(1.2)
ctx.move(to: CGPoint(x: 20 * mm, y: 14 * mm)); ctx.addLine(to: CGPoint(x: 70 * mm, y: 14 * mm)); ctx.strokePath()
for x in stride(from: 20.0, through: 70.0, by: 10.0) {
    ctx.move(to: CGPoint(x: CGFloat(x) * mm, y: 14 * mm)); ctx.addLine(to: CGPoint(x: CGFloat(x) * mm, y: 17 * mm)); ctx.strokePath()
}
texte("5 cm : vérifier à la règle (impression à 100 %)", 74 * mm, 14.5 * mm, taille: 8, centre: false)

ctx.endPDFPage()
ctx.closePDF()
print("Disque écrit : \(CommandLine.arguments[1])")
