"use client";

import React from "react";
import { MapContainer, Marker, Popup, TileLayer } from "react-leaflet";
import "leaflet/dist/leaflet.css";
import { TelanganaMapResponse } from "@/telangana/types";

export default function TelanganaProjectMap({ projects }: { projects: TelanganaMapResponse["projects"] }) {
  return (
    <MapContainer center={[17.4, 79.0]} zoom={7} scrollWheelZoom className="h-[600px] w-full rounded-xl">
      <TileLayer
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
      />
      {projects.map((project) => (
        <Marker key={project.rera_id} position={[project.latitude, project.longitude]}>
          <Popup>
            <strong>{project.project_name || "Telangana project"}</strong>
            <br />{project.rera_id}
            <br />{project.district || "District not recorded"}
          </Popup>
        </Marker>
      ))}
    </MapContainer>
  );
}
