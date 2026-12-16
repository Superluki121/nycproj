"""Karten zur Kontrolle des Mappings Station <-> Location.

1. Interaktive Karte (folium/Leaflet, HTML): Linien in MTA-Farben, alle Stationen,
   je Location eine ein-/ausblendbare Ebene mit Suchradius, Haupt- und Nachbarstationen
   und Verbindungslinien mit Distanz im Tooltip.
2. Statische Posterkarte (matplotlib, PNG + PDF): Übersicht über NYC plus ein
   Ausschnitt je Location.

Voraussetzung: build_map.py ist gelaufen.

Aufruf:
    uv run --with folium --with matplotlib python claude-prototyp/plot_map.py
"""

import argparse
import math
import os
from pathlib import Path

import folium
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.lines import Line2D

HIER = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("NYCPROJ_DATA", Path(__file__).resolve().parent / "data"))

# Rollen über Form statt Farbe, damit sie nicht mit den MTA-Linienfarben kollidieren.
STIL = {
    "haupt": {"fill": "#111111", "rand": "#ffffff", "r": 7},
    "nachbar": {"fill": "#ffffff", "rand": "#111111", "r": 5},
}
VENUE_FARBE = "#F2B705"


def lade(out: Path, venues_csv: Path, map_csv: Path):
    stations = pd.read_parquet(out / "subway_stations.parquet")
    shapes = pd.read_parquet(out / "subway_shapes.parquet")
    venues = pd.read_csv(venues_csv, dtype={"hauptstation_gtfs": str})
    mapping = pd.read_csv(map_csv, dtype={"gtfs_stop_id": str})
    mapping = mapping.merge(stations[["gtfs_stop_id", "lat", "lon"]], on="gtfs_stop_id")
    return stations, shapes, venues, mapping


def linien_polylines(shapes: pd.DataFrame, schritt: int = 3):
    """Je Shape eine Punktliste (ausgedünnt), mit Linienfarbe und -namen."""
    for (route, shape_id), g in shapes.groupby(["route_short_name", "shape_id"], sort=False):
        pts = g[["lat", "lon"]].to_numpy()
        pts = list(map(tuple, pts[::schritt])) + [tuple(pts[-1])]
        yield route, g["color"].iat[0], pts


ESRI = "https://server.arcgisonline.com/ArcGIS/rest/services/{}/MapServer/tile/{{z}}/{{y}}/{{x}}"
ESRI_ATTR = "Tiles © Esri — Esri, HERE, Garmin, © OpenStreetMap contributors, GIS User Community"


def _venue_icon() -> folium.DivIcon:
    return folium.DivIcon(icon_size=(26, 26), icon_anchor=(13, 13), html=(
        '<div style="width:26px;height:26px;border-radius:50%;background:#F2B705;border:2px solid #111;'
        'display:flex;align-items:center;justify-content:center;font-size:15px;line-height:1;'
        'box-shadow:0 1px 4px rgba(0,0,0,.4)">&#9733;</div>'))


def _label(text: str) -> folium.DivIcon:
    return folium.DivIcon(icon_size=(0, 0), icon_anchor=(-18, 10), html=(
        '<div style="white-space:nowrap;font:600 12px system-ui,sans-serif;color:#111;background:rgba(255,255,255,.9);'
        f'padding:2px 6px;border-radius:4px;box-shadow:0 1px 3px rgba(0,0,0,.3);display:inline-block">{text}</div>'))


def interaktive_karte(stations, shapes, venues, mapping, radius_m: float, ziel: Path):
    karte = folium.Map(location=[40.71, -73.92], zoom_start=11, tiles=None, control_scale=True,
                       prefer_canvas=True)
    folium.TileLayer(ESRI.format("Canvas/World_Light_Gray_Base"), attr=ESRI_ATTR, name="Karte hell",
                     max_zoom=16).add_to(karte)
    folium.TileLayer(ESRI.format("World_Imagery"), attr=ESRI_ATTR, name="Satellit",
                     max_zoom=19).add_to(karte)

    linien = folium.FeatureGroup(name="U-Bahn-Linien")
    for route, farbe, pts in linien_polylines(shapes):
        folium.PolyLine(pts, color=farbe, weight=3, opacity=0.85, tooltip=f"Linie {route}").add_to(linien)
    linien.add_to(karte)

    alle = folium.FeatureGroup(name="Alle Stationen")
    for s in stations.itertuples():
        folium.CircleMarker([s.lat, s.lon], radius=3, color="#555555", weight=1, fill=True,
                            fill_color="#ffffff", fill_opacity=1,
                            tooltip=f"{s.name} ({s.routes}) · MTA-Complex {s.station_complex_id}").add_to(alle)
    alle.add_to(karte)

    for v in venues.itertuples():
        fg = folium.FeatureGroup(name=f"{v.name} ({v.capacity:,} Plätze)".replace(",", "."))
        folium.Circle([v.lat, v.lon], radius=radius_m, color="#B8860B", weight=1.5, fill=True,
                      fill_color=VENUE_FARBE, fill_opacity=0.07, dash_array="6 6",
                      interactive=False).add_to(fg)
        teil = mapping[mapping["venue_id"] == v.venue_id].sort_values("rang", ascending=False)
        for m in teil.itertuples():
            haupt = m.rolle == "haupt"
            info = (f"<b>{m.station_name}</b> ({m.routes})<br>{'Hauptstation' if haupt else 'Nachbarstation'}"
                    f" · Rang {m.rang}<br>Distanz: {m.distanz_m:.0f} m<br>MTA-Complex {m.station_complex_id}"
                    f" · GTFS {m.gtfs_stop_id}")
            folium.PolyLine([[v.lat, v.lon], [m.lat, m.lon]], color="#111111" if haupt else "#666666",
                            weight=3 if haupt else 1.5, opacity=0.9 if haupt else 0.6,
                            dash_array=None if haupt else "4 5",
                            tooltip=f"{v.name} → {m.station_name}: {m.distanz_m:.0f} m").add_to(fg)
            folium.CircleMarker([m.lat, m.lon], radius=8 if haupt else 5.5, color="#111111",
                                weight=2.5 if haupt else 2, fill=True,
                                fill_color="#111111" if haupt else "#ffffff", fill_opacity=1,
                                tooltip=folium.Tooltip(info)).add_to(fg)
        folium.Marker([v.lat, v.lon], icon=_venue_icon(),
                      tooltip=f"<b>{v.name}</b><br>{v.capacity:,} Plätze · {v.event_types}".replace(",", "."),
                      ).add_to(fg)
        fg.add_to(karte)

    # Namen: Locations an derselben Hauptstation teilen sich ein Label (Willets Point, Stillwell Av)
    namen = folium.FeatureGroup(name="Namen der Locations")
    erste = venues["hauptstation_gtfs"].str.split(";").str[0]
    for _, g in venues.groupby(erste, sort=False):
        text = "<br>".join(g["name"].str.replace(r" \(.*\)", "", regex=True))
        folium.Marker([g["lat"].max(), g["lon"].max()], icon=_label(text), interactive=False).add_to(namen)
    namen.add_to(karte)

    # Liste zum Hinspringen + Legende
    k = karte.get_name()
    eintraege = "".join(
        f'<a href="#" onclick="{k}.flyTo([{v.lat},{v.lon}],15);return false;" '
        f'style="display:block;color:#111;text-decoration:none;padding:1px 0">{v.name.split(" (")[0]}'
        f' <span style="color:#777">{v.capacity / 1000:.1f}k</span></a>'
        for v in venues.sort_values("capacity", ascending=False).itertuples())
    n_h = (mapping["rolle"] == "haupt").sum()
    n_n = (mapping["rolle"] == "nachbar").sum()
    panel = f"""
    <div style="position:fixed;top:12px;left:56px;z-index:9999;background:rgba(255,255,255,.96);
                padding:10px 14px;border-radius:6px;box-shadow:0 2px 8px rgba(0,0,0,.25);
                font:12.5px system-ui,sans-serif;line-height:1.5;max-width:260px">
      <div style="font-weight:700;font-size:14px;margin-bottom:2px">U-Bahn-Stationen ↔ Event-Locations</div>
      <div style="color:#555;margin-bottom:8px">{len(venues)} Locations · {n_h} Haupt-, {n_n} Nachbarstationen
        (≤ {radius_m:.0f} m)</div>
      <div style="display:grid;grid-template-columns:22px 1fr;row-gap:3px;align-items:center;margin-bottom:8px">
        <span style="width:16px;height:16px;border-radius:50%;background:#F2B705;border:2px solid #111;
              font-size:10px;display:flex;align-items:center;justify-content:center">&#9733;</span><span>Location</span>
        <span style="width:14px;height:14px;border-radius:50%;background:#111;margin-left:1px"></span>
          <span>Hauptstation</span>
        <span style="width:10px;height:10px;border-radius:50%;background:#fff;border:2px solid #111;
              margin-left:2px"></span><span>Nachbarstation im Radius</span>
        <span style="width:8px;height:8px;border-radius:50%;background:#fff;border:1px solid #555;
              margin-left:4px"></span><span>übrige Station</span>
        <span style="width:16px;border-top:2px dashed #B8860B"></span><span>Suchradius</span>
      </div>
      <div style="font-weight:600;margin-bottom:2px">Zu Location springen</div>
      {eintraege}
      <a href="#" onclick="{k}.flyTo([40.72,-73.92],11);return false;"
         style="display:block;color:#0b63c5;text-decoration:none;margin-top:4px">Gesamtansicht</a>
    </div>"""
    karte.get_root().html.add_child(folium.Element(panel))
    karte.fit_bounds([[venues["lat"].min() - 0.01, venues["lon"].min() - 0.01],
                      [venues["lat"].max() + 0.01, venues["lon"].max() + 0.01]])
    folium.LayerControl(collapsed=True).add_to(karte)
    karte.save(ziel)


def _achse_vorbereiten(ax, lat0):
    ax.set_aspect(1 / math.cos(math.radians(lat0)))
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color("#cccccc")


def _linien_zeichnen(ax, shapes, lw, alpha):
    for _, farbe, pts in linien_polylines(shapes, schritt=2):
        la, lo = zip(*pts)
        ax.plot(lo, la, color=farbe, lw=lw, alpha=alpha, solid_capstyle="round", zorder=1)


def posterkarte(stations, shapes, venues, mapping, radius_m: float, ziel: Path):
    spalten = 4
    zeilen = math.ceil(len(venues) / spalten)
    fig = plt.figure(figsize=(30, 4.6 * zeilen))
    gs = fig.add_gridspec(zeilen, 2 + spalten, width_ratios=[1.1, 1.1] + [1] * spalten,
                          hspace=0.35, wspace=0.12)

    # Übersicht (links, über alle Zeilen)
    ax = fig.add_subplot(gs[:, 0:2])
    _achse_vorbereiten(ax, 40.72)
    _linien_zeichnen(ax, shapes, lw=1.4, alpha=0.8)
    ax.scatter(stations["lon"], stations["lat"], s=4, color="#888888", zorder=2)
    haupt = mapping[mapping["rolle"] == "haupt"]
    ax.scatter(haupt["lon"], haupt["lat"], s=40, color="#111111", edgecolor="white", lw=1, zorder=4)
    ax.scatter(venues["lon"], venues["lat"], s=venues["capacity"] / 60 + 60, marker="*",
               color=VENUE_FARBE, edgecolor="#111111", lw=0.8, zorder=5)
    # Locations an derselben Hauptstation (Willets Point, Stillwell Av) mit einem Label
    erste = venues["hauptstation_gtfs"].str.split(";").str[0]
    for _, g in venues.groupby(erste, sort=False):
        ax.annotate("\n".join(g["name"].str.replace(r" \(.*\)", "", regex=True)),
                    (g["lon"].max(), g["lat"].mean()), xytext=(10, 0), textcoords="offset points",
                    fontsize=10, va="center", zorder=6,
                    bbox={"boxstyle": "round,pad=0.2", "fc": "white", "ec": "none", "alpha": 0.8})
    ax.set_xlim(-74.06, -73.76)
    ax.set_ylim(40.56, 40.86)
    ax.set_title("Event-Locations und zugeordnete Subway-Hauptstationen", fontsize=17, loc="left")

    # Ausschnitte je Location
    halb_m = radius_m * 1.3
    for i, v in enumerate(venues.sort_values("capacity", ascending=False).itertuples()):
        z, s = divmod(i, spalten)
        ax = fig.add_subplot(gs[z, 2 + s])
        _achse_vorbereiten(ax, v.lat)
        dlat = halb_m / 111_320
        dlon = dlat / math.cos(math.radians(v.lat))
        _linien_zeichnen(ax, shapes, lw=2, alpha=0.45)
        nah = stations[(stations["lat"].between(v.lat - dlat, v.lat + dlat))
                       & (stations["lon"].between(v.lon - dlon, v.lon + dlon))]
        ax.scatter(nah["lon"], nah["lat"], s=10, color="#999999", zorder=2)
        # Radius als Ellipse in Grad (lon gestaucht)
        t = [k * 2 * math.pi / 120 for k in range(121)]
        ax.plot([v.lon + radius_m / 111_320 / math.cos(math.radians(v.lat)) * math.cos(a) for a in t],
                [v.lat + radius_m / 111_320 * math.sin(a) for a in t],
                color=VENUE_FARBE, lw=1.2, ls="--", zorder=2)
        teil = mapping[mapping["venue_id"] == v.venue_id]
        for m in teil.itertuples():
            ax.plot([v.lon, m.lon], [v.lat, m.lat], color="#111111",
                    lw=1.6 if m.rolle == "haupt" else 0.6, alpha=0.7, zorder=3)
            st = STIL[m.rolle]
            ax.scatter(m.lon, m.lat, s=st["r"] ** 2 * 1.6, color=st["fill"], edgecolor=st["rand"]
                       if m.rolle == "haupt" else "#111111", lw=1.2, zorder=4)

        # Hauptstationen gleichen Namens (z. B. Penn Station 1/2/3 und A/C/E) gemeinsam beschriften
        h = teil[teil["rolle"] == "haupt"]
        for name, g in h.groupby("station_name"):
            linien = " ".join(sorted(set(" ".join(g["routes"]).split())))
            ax.annotate(f"{name}\n{linien} · {g['distanz_m'].min():.0f} m",
                        (g["lon"].mean(), g["lat"].mean()), xytext=(7, -14), textcoords="offset points",
                        fontsize=8, zorder=6,
                        bbox={"boxstyle": "round,pad=0.15", "fc": "white", "ec": "none", "alpha": 0.85})
        ax.scatter(v.lon, v.lat, s=220, marker="*", color=VENUE_FARBE, edgecolor="#111111",
                   lw=0.8, zorder=5)
        ax.set_xlim(v.lon - dlon, v.lon + dlon)
        ax.set_ylim(v.lat - dlat, v.lat + dlat)
        n_nb = (teil["rolle"] == "nachbar").sum()
        ax.set_title(f"{v.name}\n{v.capacity:,} Plätze · {n_nb} Nachbarstationen".replace(",", "."),
                     fontsize=9.5, loc="left")

    legende = [
        Line2D([], [], marker="*", ls="", ms=14, color=VENUE_FARBE, mec="#111111", label="Location"),
        Line2D([], [], marker="o", ls="", ms=8, color="#111111", mec="white", label="Hauptstation"),
        Line2D([], [], marker="o", ls="", ms=7, color="white", mec="#111111",
               label=f"Nachbarstation (≤ {radius_m:.0f} m)"),
        Line2D([], [], marker="o", ls="", ms=4, color="#999999", label="übrige Station"),
        Line2D([], [], color=VENUE_FARBE, ls="--", label="Suchradius"),
    ]
    fig.legend(handles=legende, loc="upper left", bbox_to_anchor=(0.125, 0.86), frameon=True, fontsize=11)
    fig.text(0.125, 0.07, "Daten: MTA GTFS Subway (Linien, Stationen); Locations: claude-prototyp/venues_nyc.csv. "
             "Distanzen = Luftlinie zum Bahnsteigmittelpunkt.", fontsize=8, color="#555555")
    fig.savefig(ziel.with_suffix(".png"), dpi=150, bbox_inches="tight")
    fig.savefig(ziel.with_suffix(".pdf"), bbox_inches="tight")
    plt.close(fig)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", type=Path, default=DATA_DIR / "interim" / "mapping")
    p.add_argument("--venues", type=Path, default=HIER / "venues_nyc.csv")
    p.add_argument("--map", dest="map_csv", type=Path, default=HIER / "station_venue_map.csv")
    p.add_argument("--radius", type=float, default=1000.0)
    args = p.parse_args(argv)

    stations, shapes, venues, mapping = lade(args.out, args.venues, args.map_csv)
    html = args.out / "karte_station_venue.html"
    interaktive_karte(stations, shapes, venues, mapping, args.radius, html)
    poster = args.out / "poster_station_venue"
    posterkarte(stations, shapes, venues, mapping, args.radius, poster)
    print(f"{html}\n{poster}.png\n{poster}.pdf")


if __name__ == "__main__":
    main()
