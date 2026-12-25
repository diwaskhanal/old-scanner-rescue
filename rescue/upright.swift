// Prints how many degrees clockwise each photo must be turned to be upright.
// Uses the Mac's own face detection. Nothing leaves this computer.
import Foundation
import Vision
import ImageIO
let turns: [(Int, CGImagePropertyOrientation)] = [(0,.up),(90,.right),(180,.down),(270,.left)]
for path in CommandLine.arguments.dropFirst() {
    guard let src = CGImageSourceCreateWithURL(URL(fileURLWithPath: path) as CFURL, nil),
          let img = CGImageSourceCreateThumbnailAtIndex(src, 0, [kCGImageSourceCreateThumbnailFromImageAlways: true,
              kCGImageSourceThumbnailMaxPixelSize: 1600] as CFDictionary) else { print("error"); continue }
    var scores: [(Int, Double, Int)] = []
    for (deg, o) in turns {
        let req = VNDetectFaceCaptureQualityRequest()
        try? VNImageRequestHandler(cgImage: img, orientation: o).perform([req])
        var s = 0.0, n = 0
        for f in req.results ?? [] {
            let roll = abs(f.roll?.doubleValue ?? 0)
            if roll < 0.8 { s += Double(f.confidence) * (0.2 + Double(f.faceCaptureQuality ?? 0)) * cos(roll); n += 1 }
        }
        scores.append((deg, s, n))
    }
    let r = scores.sorted { $0.1 > $1.1 }
    let sure = r[0].1 > 0.15 && r[0].1 > 1.5 * r[1].1
    print(sure ? "\(r[0].0)" : "unsure", scores.map { "\($0.0):\(String(format: "%.2f", $0.1))/\($0.2)" }.joined(separator: " "))
}
