import { useEffect, useRef } from 'react'
import type { TrackFrameMeta, VideoTracksResponse } from '../types/api'

interface TrackedVideoPlayerProps {
  src: string
  zone: string
  tracks?: VideoTracksResponse
  showOverlay: boolean
}

function findNearestFrame(frames: TrackFrameMeta[], t: number): TrackFrameMeta | null {
  if (!frames.length) return null
  let lo = 0
  let hi = frames.length - 1
  while (lo < hi) {
    const mid = (lo + hi) >> 1
    if (frames[mid].t < t) lo = mid + 1
    else hi = mid
  }
  if (lo > 0 && Math.abs(frames[lo - 1].t - t) < Math.abs(frames[lo].t - t)) {
    return frames[lo - 1]
  }
  return frames[lo]
}

export function TrackedVideoPlayer({ src, zone, tracks, showOverlay }: TrackedVideoPlayerProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  useEffect(() => {
    let rafId = 0

    const draw = () => {
      const video = videoRef.current
      const canvas = canvasRef.current
      if (video && canvas) {
        const rect = video.getBoundingClientRect()
        const cw = Math.max(1, Math.round(rect.width))
        const ch = Math.max(1, Math.round(rect.height))
        if (canvas.width !== cw || canvas.height !== ch) {
          canvas.width = cw
          canvas.height = ch
        }

        const ctx = canvas.getContext('2d')
        if (ctx) {
          ctx.clearRect(0, 0, cw, ch)
          if (showOverlay && tracks && tracks.frames.length > 0 && video.videoWidth > 0 && video.videoHeight > 0) {
            // Compute actual rendered video box inside object-contain container
            const videoAspect = video.videoWidth / video.videoHeight
            const boxAspect = cw / ch
            let rw = cw
            let rh = ch
            let ox = 0
            let oy = 0
            if (videoAspect > boxAspect) {
              rh = cw / videoAspect
              oy = (ch - rh) / 2
            } else {
              rw = ch * videoAspect
              ox = (cw - rw) / 2
            }

            const frame = findNearestFrame(tracks.frames, video.currentTime)
            if (frame) {
              // Top HUD bar
              ctx.fillStyle = 'rgba(15, 23, 42, 0.78)'
              ctx.fillRect(ox, oy, rw, 24)
              ctx.fillStyle = '#f1f5f9'
              ctx.font = '600 11px ui-monospace, SFMono-Regular, Menlo, monospace'
              const hud = `DRONE-FLYT-01 | ${zone.toUpperCase()} | ${tracks.detector} | PERSON:${frame.person_count} VEHICLE:${frame.vehicle_count} BIKE:${frame.bike_count} | ${frame.lighting} | F#${frame.frame_idx}`
              ctx.fillText(hud, ox + 10, oy + 16, rw - 20)

              for (const obj of frame.objects) {
                const isPerson = obj.label === 'PERSON'
                const isBike = obj.label === 'BICYCLE' || obj.label === 'MOTORCYCLE'
                const strokeColor = isPerson ? '#22c55e' : isBike ? '#f59e0b' : '#38bdf8'

                // Movement trail
                if (obj.trail.length >= 2) {
                  ctx.strokeStyle = strokeColor
                  ctx.lineWidth = 2
                  ctx.beginPath()
                  obj.trail.forEach(([nx, ny], idx) => {
                    const px = ox + nx * rw
                    const py = oy + ny * rh
                    if (idx === 0) ctx.moveTo(px, py)
                    else ctx.lineTo(px, py)
                  })
                  ctx.stroke()
                }

                // Bounding box
                const [bx, by, bw, bh] = obj.bbox
                const x1 = ox + bx * rw
                const y1 = oy + by * rh
                const w = bw * rw
                const h = bh * rh

                ctx.strokeStyle = strokeColor
                ctx.lineWidth = 2
                ctx.strokeRect(x1, y1, w, h)

                // Label pill
                const colorPrefix = obj.color ? `${obj.color} ` : ''
                const confPct = Math.round(obj.confidence * 100)
                const motion = obj.moving ? 'Moving' : 'Stationary'
                const labelText = `${colorPrefix}${obj.label} #${obj.track_id} (${confPct}%) | ${motion}`

                ctx.font = '600 11px ui-sans-serif, system-ui, sans-serif'
                const textW = ctx.measureText(labelText).width
                const pillY = Math.max(oy + 26, y1 - 18)
                ctx.fillStyle = strokeColor
                ctx.fillRect(x1, pillY, textW + 10, 17)
                ctx.fillStyle = '#0f172a'
                ctx.fillText(labelText, x1 + 5, pillY + 12)
              }
            }
          }
        }
      }
      rafId = window.requestAnimationFrame(draw)
    }

    rafId = window.requestAnimationFrame(draw)
    return () => window.cancelAnimationFrame(rafId)
  }, [tracks, zone, showOverlay])

  return (
    <div className="relative w-full h-80 rounded-lg bg-black border border-slate-200 overflow-hidden">
      <video
        ref={videoRef}
        key={src}
        src={src}
        autoPlay
        loop
        muted
        playsInline
        controls
        crossOrigin="anonymous"
        className="w-full h-full object-contain"
      />
      <canvas
        ref={canvasRef}
        className="pointer-events-none absolute inset-0 w-full h-full"
      />
    </div>
  )
}
