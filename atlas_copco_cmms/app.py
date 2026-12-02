# -*- coding: utf-8 -*-
"""
Created on Wed Dec  2 17:35:08 2026

@author: Gökçe Nur Yıldız
"""

import os
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta
from generate_data import create_databases

# Sayfa yapılandırması (Tarayıcı sekme başlığı ve geniş ekran düzeni)
st.set_page_config(page_title="Atlas Copco Maintenance Planning (CMMS)", layout="wide")

# Eğer CSV dosyaları klasörde yoksa (örneğin bulutta ilk açılışta) otomatik oluştur
if not (os.path.exists("models_catalog.csv") and os.path.exists("fleet_inventory.csv") and os.path.exists("maintenance_history.csv")):
    create_databases()

# CSV veri tabanlarını önbelleğe (RAM) alarak hızlı okuma sağlayan fonksiyon
@st.cache_data
def load_data():
    catalog = pd.read_csv("models_catalog.csv")
    fleet = pd.read_csv("fleet_inventory.csv")
    history = pd.read_csv("maintenance_history.csv")
    return catalog, fleet, history

catalog_df, fleet_df, history_df = load_data()

# Ana başlık ve proje açıklaması
st.title("🏭 Atlas Copco Industrial Compressor Maintenance Planning System")
st.markdown("Preventive and Planned Maintenance (**Service Plan A / B / C / Overhaul**) tracking system across **40 compressor models**.")

# Sol yan menü: Seri ve Model seçimi
st.sidebar.header("🔍 Equipment / Model Lookup")
selected_series = st.sidebar.selectbox("1. Select Compressor Series:", ["All"] + list(fleet_df["series"].unique()))

filtered_fleet = fleet_df if selected_series == "All" else fleet_df[fleet_df["series"] == selected_series]
selected_model = st.sidebar.selectbox("2. Select Model Code:", filtered_fleet["model_code"].unique())

# Seçilen modele ait fiziksel cihaz bilgilerini çekiyoruz
device_row = filtered_fleet[filtered_fleet["model_code"] == selected_model].iloc[0]
device_id = device_row["device_id"]

st.sidebar.info(f"**Asset ID:** `{device_id}`\n\n**Location:** {device_row['location']}\n\n**Motor Power:** {device_row['power_kw']} kW")

# Sıradaki bakım eşik saatini, türünü ve tahmini tarihini hesaplayan algoritma
def get_next_maintenance(current_hour, daily_hours, model_code):
    # Bir sonraki 4000 saatlik bakım eşiğini bul
    next_milestone = ((current_hour // 4000) + 1) * 4000
    remaining_hours = next_milestone - current_hour
    days_left = int(remaining_hours / daily_hours)
    estimated_date = datetime(2026, 12, 2) + timedelta(days=days_left)

    # Eşik saatin hangi bakım paketine (Check A/B/C/D) denk geldiğini belirle
    if next_milestone % 32000 == 0:
        next_type = "Major Overhaul (Check D)"
    elif next_milestone % 16000 == 0:
        next_type = "Service Plan C (Check C)"
    elif next_milestone % 8000 == 0:
        next_type = "Service Plan B (Check B)"
    else:
        next_type = "Service Plan A (Check A)"

    # Katalog tablosundan ilgili model ve bakım türünün detaylarını çek
    plan_details = catalog_df[
        (catalog_df["model_code"] == model_code) &
        (catalog_df["maintenance_type"] == next_type)
    ].iloc[0]

    return next_milestone, remaining_hours, days_left, estimated_date.strftime("%Y-%m-%d"), plan_details

next_hour, rem_hours, days_left, est_date, plan_info = get_next_maintenance(
    device_row["current_hours"], device_row["daily_operating_hours"], selected_model
)

# Üst bölüm: 4 adet özet KPI kartı
col1, col2, col3, col4 = st.columns(4)
col1.metric("Current Running Hours", f"{device_row['current_hours']:,} hrs", f"Daily Avg: {device_row['daily_operating_hours']} hrs/day")
col2.metric("Next Scheduled Maintenance", plan_info["maintenance_type"], f"Target: {next_hour:,} hrs")
col3.metric("Remaining Time & Est. Date", f"{rem_hours:,} hrs ({days_left} days)", f"Due Date: {est_date}")
col4.metric("Est. Cost & Labor", f"${plan_info['cost_usd']:,.2f}", f"{plan_info['man_hours']} Man-Hrs | {plan_info['downtime_hours']} hrs Downtime")

st.divider()

# Orta bölüm: Sol tarafta sıradaki iş emri, sağ tarafta geçmiş bakım kayıtları
left_col, right_col = st.columns([1, 1.3])

with left_col:
    st.subheader("📋 Next Maintenance Work Order")
    st.warning(f"**Maintenance Package:** {plan_info['maintenance_type']} (@ {next_hour:,} hrs)")
    st.write(f"**Inspection & Replacement Checklist:** {plan_info['checklist']}")
    st.write(f"**Required Labor (Man-Hours):** {plan_info['man_hours']} man-hours")
    st.write(f"**Planned Downtime:** {plan_info['downtime_hours']} hours")
    st.write(f"**Spare Parts + Service Cost:** ${plan_info['cost_usd']:,.2f}")

    # Yeni bakım tamamlama ve veri tabanını güncelleme paneli
    with st.expander("✅ Mark This Maintenance as Completed"):
        note = st.text_input("Technician Note:", value="OEM service kit installed, pressure and temperature tests passed.")
        if st.button("Log Maintenance & Update Running Hours"):
            # Yeni bakım kaydını oluştur
            new_record = pd.DataFrame([{
                "record_id": int(history_df["record_id"].max() + 1) if not history_df.empty else 1001,
                "device_id": device_id,
                "model_code": selected_model,
                "maintenance_done": plan_info["maintenance_type"],
                "maintenance_hours": next_hour,
                "date": "2026-12-02",
                "technician_note": note
            }])
            # Geçmiş tablosuna ekle ve diske kaydet
            updated_history = pd.concat([history_df, new_record], ignore_index=True)
            updated_history.to_csv("maintenance_history.csv", index=False)

            # Envanter tablosundaki cihaz saatini güncelle ve diske kaydet
            fleet_df.loc[fleet_df["device_id"] == device_id, "current_hours"] = next_hour
            fleet_df.to_csv("fleet_inventory.csv", index=False)

            # Önbelleği temizle ve ekranı yeni verilerle yenile
            st.cache_data.clear()
            st.success(f"Maintenance at {next_hour} hrs logged for {device_id}! Refreshing...")
            st.rerun()

with right_col:
    st.subheader("📜 Maintenance History Log")
    device_history = history_df[history_df["device_id"] == device_id].sort_values(by="maintenance_hours", ascending=False)
    if device_history.empty:
        st.info("This asset has not reached its first 4,000-hour maintenance interval yet.")
    else:
        st.dataframe(
            device_history[["date", "maintenance_hours", "maintenance_done", "technician_note"]],
            use_container_width=True,
            hide_index=True
        )

st.divider()

# Alt bölüm: Seçilen modelin tüm resmi bakım standartları kataloğu
st.subheader(f"📖 {selected_model} Official Preventive Maintenance Schedule")
model_catalog = catalog_df[catalog_df["model_code"] == selected_model]
st.dataframe(
    model_catalog[["maintenance_type", "interval_hours", "man_hours", "downtime_hours", "cost_usd", "checklist"]],
    use_container_width=True,
    hide_index=True
)