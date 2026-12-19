import { forwardRef, useEffect, useImperativeHandle, useMemo, useRef } from "react";
import L, { CRS } from "leaflet";
import { ImageOverlay, MapContainer, Rectangle, useMap } from "react-leaflet";
import "leaflet/dist/leaflet.css";

export interface PixelBox {
  x: number;
  y: number;
  width: number;
  height: number;
  label?: string;
  score?: number | null;
  color?: string;
}

export interface RasterMapHandle {
  map: L.Map | null;
}

interface RasterMapProps {
  /** Rendered PNG preview URL (from `/images/{id}/preview`). */
  imageUrl: string | null;
  /** Native raster dimensions, used to build the CRS.Simple extent. */
  width: number;
  height: number;
  /** Optional second overlay (e.g. a change heatmap) drawn above the raster. */
  overlayUrl?: string | null;
  overlayOpacity?: number;
  boxes?: PixelBox[];
  interactive?: boolean;
  className?: string;
  /** Called with the Leaflet map whenever the viewport changes. */
  onViewportChange?: (map: L.Map) => void;
}

function ViewportReporter({ onViewportChange }: { onViewportChange?: (map: L.Map) => void }) {
  const map = useMap();
  useEffect(() => {
    if (!onViewportChange) return;
    const handler = () => onViewportChange(map);
    map.on("moveend zoomend", handler);
    return () => {
      map.off("moveend zoomend", handler);
    };
  }, [map, onViewportChange]);
  return null;
}

/**
 * Fit the viewport to the raster extent exactly once per map instance and
 * per distinct extent. Because `bounds` is memoised by the parent, ordinary
 * re-renders no longer reset the operator's pan/zoom.
 */
function FitOnLoad({ bounds }: { bounds: L.LatLngBoundsExpression }) {
  const map = useMap();
  const fitted = useRef<{ map: L.Map; bounds: L.LatLngBoundsExpression } | null>(null);
  useEffect(() => {
    if (fitted.current && fitted.current.map === map && fitted.current.bounds === bounds) {
      return;
    }
    fitted.current = { map, bounds };
    map.fitBounds(bounds, { padding: [12, 12] });
  }, [map, bounds]);
  return null;
}

/**
 * Leaflet canvas in `CRS.Simple` pixel space. Renders the real uploaded raster
 * (served as a PNG preview by the backend) with optional vector overlays, and
 * supports pan/zoom without any external tile server.
 */
export const RasterMap = forwardRef<RasterMapHandle, RasterMapProps>(function RasterMap(
  {
    imageUrl,
    width,
    height,
    overlayUrl,
    overlayOpacity = 0.55,
    boxes = [],
    interactive = true,
    className,
    onViewportChange,
  },
  ref,
) {
  const mapRef = useRef<L.Map | null>(null);
  useImperativeHandle(ref, () => ({ get map() { return mapRef.current; } }));

  const bounds = useMemo<L.LatLngBoundsExpression>(
    () => [
      [0, 0],
      [height, width],
    ],
    [height, width],
  );

  return (
    <MapContainer
      ref={(instance) => {
        mapRef.current = instance;
      }}
      crs={CRS.Simple}
      bounds={bounds}
      minZoom={-6}
      maxZoom={6}
      zoomSnap={0.25}
      zoomControl={interactive}
      dragging={interactive}
      scrollWheelZoom={interactive}
      doubleClickZoom={interactive}
      attributionControl={false}
      className={className}
      style={{ width: "100%", height: "100%", background: "#060a14" }}
    >
      {imageUrl && <ImageOverlay url={imageUrl} bounds={bounds} opacity={1} />}
      {overlayUrl && (
        <ImageOverlay url={overlayUrl} bounds={bounds} opacity={overlayOpacity} />
      )}
      {boxes.map((box, index) => (
        <Rectangle
          key={`${box.label ?? "box"}-${index}`}
          bounds={[
            [box.y, box.x],
            [box.y + box.height, box.x + box.width],
          ]}
          pathOptions={{
            color: box.color ?? "#00f2fe",
            weight: 1.5,
            fillOpacity: 0.08,
          }}
        />
      ))}
      <FitOnLoad bounds={bounds} />
      <ViewportReporter onViewportChange={onViewportChange} />
    </MapContainer>
  );
});
