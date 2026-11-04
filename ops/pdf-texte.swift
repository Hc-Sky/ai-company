// Texte intégral d'un PDF, page par page (PDFKit, macOS). Utilisé par coordination/cerveau.py pour la provenance.
import PDFKit
guard CommandLine.arguments.count == 2, let doc = PDFDocument(url: URL(fileURLWithPath: CommandLine.arguments[1])) else { exit(2) }
for i in 0..<doc.pageCount {
  print("=== page \(i + 1) ===")
  print(doc.page(at: i)?.string ?? "")
}
