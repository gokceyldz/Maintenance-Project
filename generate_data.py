"""
Created on Wed Dec  2 17:33:22 2026

@author: Gökçe Nur Yıldız
"""

import pandas as pd
import random
from datetime import datetime, timedelta

def create_databases():
    #KOMPRESÖR MODELİNİN TANIMLANMASI (Model Kodu, Seri Adı, Motor Gücü kW)
    models_data = [
        # GA Serisi (Standart Sabit Devirli - 16 Model)
        ("GA-7", "GA Series (Standard)", 7), ("GA-11", "GA Series (Standard)", 11),
        ("GA-15", "GA Series (Standard)", 15), ("GA-22", "GA Series (Standard)", 22),
        ("GA-30", "GA Series (Standard)", 30), ("GA-37", "GA Series (Standard)", 37),
        ("GA-45", "GA Series (Standard)", 45), ("GA-55", "GA Series (Standard)", 55),
        ("GA-75", "GA Series (Standard)", 75), ("GA-90", "GA Series (Standard)", 90),
        ("GA-110", "GA Series (Standard)", 110), ("GA-132", "GA Series (Standard)", 132),
        ("GA-160", "GA Series (Standard)", 160), ("GA-200", "GA Series (Standard)", 200),
        ("GA-250", "GA Series (Standard)", 250), ("GA-315", "GA Series (Standard)", 315),

        # GA+ Serisi (Yüksek Verimli - 9 Model)
        ("GA-30+", "GA+ Series", 30), ("GA-37+", "GA+ Series", 37),
        ("GA-45+", "GA+ Series", 45), ("GA-55+", "GA+ Series", 55),
        ("GA-75+", "GA+ Series", 75), ("GA-90+", "GA+ Series", 90),
        ("GA-110+", "GA+ Series", 110), ("GA-132+", "GA+ Series", 132),
        ("GA-160+", "GA+ Series", 160),

        # GA VSD / VSD+ Serisi (Değişken Devirli İnverterli - 7 Model)
        ("GA-7VSD+", "GA VSD / VSD+ Series", 7), ("GA-15VSD+", "GA VSD / VSD+ Series", 15),
        ("GA-37VSD+", "GA VSD / VSD+ Series", 37), ("GA-75VSD+", "GA VSD / VSD+ Series", 75),
        ("GA-110VSD+", "GA VSD / VSD+ Series", 110), ("GA-160VSD", "GA VSD / VSD+ Series", 160),
        ("GA-315VSD", "GA VSD / VSD+ Series", 315),

        # ZR / ZT Serisi (Yağsız / Oil-Free - 8 Model)
        ("ZT-55", "ZR / ZT Series (Oil-Free)", 55), ("ZR-75", "ZR / ZT Series (Oil-Free)", 75),
        ("ZR-90", "ZR / ZT Series (Oil-Free)", 90), ("ZT-145", "ZR / ZT Series (Oil-Free)", 145),
        ("ZR-160", "ZR / ZT Series (Oil-Free)", 160), ("ZR-315", "ZR / ZT Series (Oil-Free)", 315),
        ("ZR-500", "ZR / ZT Series (Oil-Free)", 500), ("ZR-750", "ZR / ZT Series (Oil-Free)", 750),
    ]

    catalog_rows = []

    # Her model için kW ve teknoloji tipine göre 4 kademeli bakım planı
    for model, series, kw in models_data:
        is_oil_free = "Oil-Free" in series
        is_vsd = "VSD" in series

        # Yağsız ve VSD modeller için parça/işçilik maliyet çarpanları
        tech_multiplier = 1.45 if is_oil_free else (1.15 if is_vsd else 1.0)
        kw_factor = 1 + (kw / 100.0)  #kw arttıkca bakım süresi ve gerekli adam sayısı artıyor

        plans = [
            {
                "maintenance_type": "Service Plan A (Check A)",
                "interval_hours": 4000,
                "man_hours": round(1.5 * kw_factor * (1.2 if is_oil_free else 1.0), 1), # yağsız ZR/ZT serilerinde çift kademeli sıkıştırma bloğu bulunduğu için bu sonuca ek olarak 1.2 teknoloji çarpanı uygulanır
                "downtime_hours": round(2.0 * kw_factor, 1),
                "cost_usd": round((220 + kw * 3.2) * tech_multiplier, 2),
                "checklist": (
                    "Air filter cleaning, gearbox oil level check, intercooler differential pressure test"
                    if is_oil_free else
                    "Roto-Inject fluid replacement, oil filter replacement, condensate drain valve test"
                )
            },
            {
                "maintenance_type": "Service Plan B (Check B)",
                "interval_hours": 8000,
                "man_hours": round(3.5 * kw_factor * (1.2 if is_oil_free else 1.0), 1),  # yağsız ZR/ZT serilerinde çift kademeli sıkıştırma bloğu bulunduğu için bu sonuca ek olarak 1.2 teknoloji çarpanı uygulanır
                "downtime_hours": round(4.5 * kw_factor, 1),
                "cost_usd": round((550 + kw * 6.8) * tech_multiplier, 2),
                "checklist": (
                    "Air filter kit replacement, intercooler/aftercooler cleaning, check-valve and sensor calibration"
                    if is_oil_free else
                    "Air filter, oil separator kit, thermostatic valve, and minimum pressure valve overhaul"
                )
            },
            {
                "maintenance_type": "Service Plan C (Check C)",
                "interval_hours": 16000,
                "man_hours": round(8.0 * kw_factor * (1.3 if is_oil_free else 1.0), 1),
                "downtime_hours": round(12.0 * kw_factor, 1),
                "cost_usd": round((1400 + kw * 14.5) * tech_multiplier, 2),
                "checklist": (
                    "Synthetic gearbox oil change, coupling element replacement, solenoid valves, cooling water circuit service"
                    if is_oil_free else
                    "Roto-Xtend synthetic oil change, main motor bearing greasing, unloader valve and hose set replacement"
                )
            },
            {
                "maintenance_type": "Major Overhaul (Check D)",
                "interval_hours": 32000,
                "man_hours": round(24.0 * kw_factor * (1.35 if is_oil_free else 1.0), 1),
                "downtime_hours": round(36.0 * kw_factor, 1),
                "cost_usd": round((4500 + kw * 38.0) * tech_multiplier, 2),
                "checklist": (
                    "LP/HP rotor elements (Air-End) overhaul, shaft seals replacement, main motor winding & bearing refurbishment"
                    if is_oil_free else
                    "Complete screw element (Air-End) bearing & seal overhaul, main motor refurbishment, cooler core replacement"
                )
            }
        ]

        for p in plans:
            catalog_rows.append({
                "model_code": model,
                "series": series,
                "power_kw": kw,
                **p
            })

    df_catalog = pd.DataFrame(catalog_rows)
    df_catalog.to_csv("models_catalog.csv", index=False)

    # 2. FABRİKA FİLO ENVANTERİ VE GEÇMİŞ BAKIM KAYITLARINI OLUŞTURMA
    locations = ["Assembly Line-1", "Paint Shop", "CNC Workshop", "Packaging Unit", "Clean Room (Pharma)", "Foundry", "Main Air Station"]
    random.seed(42)
    base_date = datetime(2026, 12, 2)

    fleet_rows = []
    history_rows = []
    record_id = 1001

    for model, series, kw in models_data:
        device_id = f"CMP-{model}-01"
        current_hours = random.randint(2500, 31200)
        daily_hours = random.choice([12, 16, 20, 24])
        loc = "Clean Room (Pharma)" if "Oil-Free" in series else random.choice(locations)

        fleet_rows.append({
            "device_id": device_id,
            "model_code": model,
            "series": series,
            "power_kw": kw,
            "location": loc,
            "current_hours": current_hours,
            "daily_operating_hours": daily_hours,
            "last_updated": base_date.strftime("%Y-%m-%d")
        })

        # Cihazın mevcut saatine kadar geçmişte tamamlanmış 4000 saatlik periyotları logluyoruz
        completed_milestones = range(4000, current_hours + 1, 4000)
        for m_hour in completed_milestones:
            if m_hour % 32000 == 0:
                b_type = "Major Overhaul (Check D)"
            elif m_hour % 16000 == 0:
                b_type = "Service Plan C (Check C)"
            elif m_hour % 8000 == 0:
                b_type = "Service Plan B (Check B)"
            else:
                b_type = "Service Plan A (Check A)"

            hours_ago = current_hours - m_hour
            days_ago = int(hours_ago / daily_hours)
            b_date = (base_date - timedelta(days=days_ago)).strftime("%Y-%m-%d")

            history_rows.append({
                "record_id": record_id,
                "device_id": device_id,
                "model_code": model,
                "maintenance_done": b_type,
                "maintenance_hours": m_hour,
                "date": b_date,
                "technician_note": f"{m_hour}-hour preventive maintenance completed per Atlas Copco OEM standards."
            })
            record_id += 1

    pd.DataFrame(fleet_rows).to_csv("fleet_inventory.csv", index=False)
    pd.DataFrame(history_rows).to_csv("maintenance_history.csv", index=False)

if __name__ == "__main__":
    create_databases()
    print("db created")
