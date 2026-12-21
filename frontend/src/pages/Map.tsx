import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { api } from '../services/api';
import { useAsync } from '../hooks/useAsync';
import { PageHeader, LoadingState, ErrorState } from '../components/States';

// Fix missing marker icons in Vite/React
import L from 'leaflet';
import icon from 'leaflet/dist/images/marker-icon.png';
import iconShadow from 'leaflet/dist/images/marker-shadow.png';

let DefaultIcon = L.icon({
  iconUrl: icon,
  shadowUrl: iconShadow,
  iconSize: [25, 41],
  iconAnchor: [12, 41]
});
L.Marker.prototype.options.icon = DefaultIcon;

const MapView = () => {
  const { data, loading, error, reload } = useAsync(async () => {
    const [cust, loc] = await Promise.all([api.get('/customers'), api.get('/locations')]);
    return { customers: cust.data as any[], locations: loc.data as any[] };
  }, 'Failed to load map data');
  const customers = data?.customers ?? [];
  const locations = data?.locations ?? [];

  // Center on Baku
  const defaultCenter: [number, number] = [40.4093, 49.8671];

  return (
    <div className="space-y-4">
      <PageHeader title="Logistics Map" subtitle="Warehouses and customers with a map position" />
      {loading && <LoadingState label="Loading map..." />}
      {error && <ErrorState message={error} onRetry={reload} />}
      <div role="region" aria-label="Map" className="relative z-0 h-[65dvh] w-full overflow-hidden rounded-xl border border-gray-200 shadow-sm lg:h-[calc(100dvh-12rem)]">
        <MapContainer center={defaultCenter} zoom={11} className="h-full w-full">
          <TileLayer
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            attribution='&copy; OpenStreetMap contributors'
          />
          {locations.map(loc => (
            loc.latitude && loc.longitude && (
              <Marker key={loc.id} position={[loc.latitude, loc.longitude]}>
                <Popup>
                  <strong>Warehouse: {loc.name}</strong><br/>
                  {loc.address}
                </Popup>
              </Marker>
            )
          ))}
          {customers.map(cust => (
            cust.latitude && cust.longitude && (
              <Marker key={cust.id} position={[cust.latitude, cust.longitude]}>
                <Popup>
                  <strong>Customer: {cust.name}</strong><br/>
                  {cust.phone}
                </Popup>
              </Marker>
            )
          ))}
        </MapContainer>
      </div>
    </div>
  );
};

export default MapView;