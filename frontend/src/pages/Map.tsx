import { useEffect, useState } from 'react';
import { MapContainer, TileLayer, Marker, Popup } from 'react-leaflet';
import 'leaflet/dist/leaflet.css';
import { api } from '../services/api';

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
  const [customers, setCustomers] = useState<any[]>([]);
  const [locations, setLocations] = useState<any[]>([]);

  useEffect(() => {
    const fetchData = async () => {
      try {
        const custRes = await api.get('/customers');
        const locRes = await api.get('/locations');
        setCustomers(custRes.data);
        setLocations(locRes.data);
      } catch (error) {
        console.error("Failed to fetch map data", error);
      }
    };
    fetchData();
  }, []);

  // Center on Baku
  const defaultCenter: [number, number] = [40.4093, 49.8671];

  return (
    <div className="space-y-6 h-[calc(100vh-8rem)]">
      <h1 className="text-2xl font-bold text-gray-900">Logistics Map</h1>
      <div className="h-full w-full overflow-hidden rounded-lg border border-gray-200 shadow-sm relative z-0">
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