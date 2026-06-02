# Multi-Table CSV Database Schema Documentation

## Overview
This system interrelates 4 CSV data sources to enable complex joins and queries across them using natural language.

## Database Schema

### 1. complaints (Main Transaction Table)
**File:** `complaints1.csv`
**Primary Key:** `fid`

| Column | Type | Description | Foreign Key |
|--------|------|-------------|-------------|
| fid | INTEGER | Unique complaint identifier | - |
| firm_name | TEXT | Name of the firm | - |
| reg_no | TEXT | Registration number | - |
| complaint_no | TEXT | Complaint reference number | - |
| complaint_date | DATE | Date of complaint | - |
| district_id | INTEGER | District identifier | → districts.district_id |
| office_code | TEXT | Office code | → offices.office_code |
| ps_code | TEXT | Police station code | → police_stations.ps_code |
| section | TEXT | Legal section | - |
| subject | TEXT | Complaint subject | - |
| action | TEXT | Action taken | - |
| status | TEXT | Complaint status | - |

### 2. districts (Master Table)
**File:** `districts.csv`
**Primary Key:** `district_id`

| Column | Type | Description |
|--------|------|-------------|
| district_id | INTEGER | Unique district identifier |
| district_name_en | TEXT | District name in English |
| district_name_np | TEXT | District name in Nepali |

### 3. offices (Master Table)
**File:** `offices.csv`
**Primary Key:** `office_code`

| Column | Type | Description | Foreign Key |
|--------|------|-------------|-------------|
| office_code | TEXT | Unique office code | - |
| office_name_en | TEXT | Office name in English | - |
| office_name_np | TEXT | Office name in Nepali | - |
| district_id | INTEGER | District identifier | → districts.district_id |

### 4. police_stations (Master Table)
**File:** `police-stations.csv`
**Primary Key:** `ps_code`

| Column | Type | Description | Foreign Key |
|--------|------|-------------|-------------|
| ps_code | TEXT | Unique police station code | - |
| ps_name_en | TEXT | Police station name in English | - |
| ps_name_np | TEXT | Police station name in Nepali | - |
| district_id | INTEGER | District identifier | → districts.district_id |

## Table Relationships Diagram

```
┌─────────────────┐
│    districts    │
│                 │
│ PK: district_id │
│ - district_name_en
│ - district_name_np
└─────────────────┘
         ▲
         │
         │ district_id
         │
    ┌────┴────────────────────────────────────┐
    │                                         │
    │                                         │
┌───────────────┐                    ┌──────────────────┐
│    offices    │                    │ police_stations  │
│               │                    │                  │
│ PK: office_