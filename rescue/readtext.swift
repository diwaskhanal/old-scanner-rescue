// Prints how far to turn a picture so its writing can be read, then the writing.
// With --places it prints each line of an upright picture and where it is, as parts of the
// width and height from the top left: x, y, width, height, the words, with tabs between.
// Uses the Mac's own text recognition. Nothing leaves this computer.
import Foundation
import Vision
import ImageIO
let turns: [(Int, CGImagePropertyOrientation)] = [(0,.up),(90,.right),(180,.down),(270,.left)]
let places = CommandLine.arguments.contains("--places")
guard CommandLine.arguments.count > 1,
      let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: CommandLine.arguments.last!) as CFURL, nil),
      let img = CGImageSourceCreateThumbnailAtIndex(src, 0, [kCGImageSourceCreateThumbnailFromImageAlways: true,
          kCGImageSourceThumbnailMaxPixelSize: 3000] as CFDictionary) else { exit(1) }
if places {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = true }
    try? VNImageRequestHandler(cgImage: img, orientation: .up).perform([req])
    for r in req.results ?? [] {
        guard let t = r.topCandidates(1).first, t.confidence >= 0.3 else { continue }
        let b = r.boundingBox
        print(b.minX, 1 - b.maxY, b.width, b.height, t.string.replacingOccurrences(of: "\t", with: " "), separator: "\t")
    }
    exit(0)
}
var best = (turn: 0, score: 0.0, lines: [String]())
for (deg, o) in turns {
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    if #available(macOS 13.0, *) { req.automaticallyDetectsLanguage = true }
    try? VNImageRequestHandler(cgImage: img, orientation: o).perform([req])
    var score = 0.0, lines = [String]()
    for r in req.results ?? [] {
        guard let t = r.topCandidates(1).first, t.confidence >= 0.3 else { continue }
        // upright writing sits in boxes that are wider than tall
        let wide = r.boundingBox.width * Double(o == .up || o == .down ? img.width : img.height)
        let tall = r.boundingBox.height * Double(o == .up || o == .down ? img.height : img.width)
        if t.string.count > 2 && wide < tall { continue }
        score += Double(t.confidence) * Double(t.string.count)
        lines.append(t.string)
    }
    if score > best.score * 1.1 { best = (deg, score, lines) }
}
print(best.turn)
print(best.lines.joined(separator: "\n"))
