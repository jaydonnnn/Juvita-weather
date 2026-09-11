"""KNMI radar_forecast/2.0 reader. No image-colour sampling or extrapolation."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import math
import re
import h5py
import numpy as np
from pyproj import Proj

UTC = timezone.utc

def scalar(value):
    return np.asarray(value).reshape(-1)[0].item()

def text(value):
    value = scalar(value)
    return value.decode('ascii') if isinstance(value, bytes) else str(value)

def timestamp(value):
    # English month names are parsed explicitly, independent of server locale.
    date, clock = text(value).split(';')
    day, month, year = date.split('-')
    months = ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC']
    return datetime.fromisoformat(f'{year}-{months.index(month.upper())+1:02d}-{day}T{clock}').replace(tzinfo=UTC)

def iso(date):
    return date.astimezone(UTC).isoformat(timespec='seconds').replace('+00:00', 'Z')

@dataclass
class RadarRun:
    issued_at: datetime
    dates: list
    amounts: np.ndarray
    projection: object
    origin_x: float
    origin_y: float
    pixel_x: float
    pixel_y: float

    @classmethod
    def read(cls, path: Path):
        with h5py.File(path, 'r') as f:
            geo = f['geographic'].attrs
            if text(geo['geo_pixel_def']) != 'LU' or text(geo['geo_dim_pixel']) != 'KM,KM':
                raise ValueError('Unsupported pixel definition or units')
            rows, cols = int(scalar(geo['geo_number_rows'])), int(scalar(geo['geo_number_columns']))
            if (rows, cols) != (765, 700):
                raise ValueError('Unexpected radar_forecast 2.0 dimensions')
            proj = Proj(text(f['geographic/map_projection'].attrs['projection_proj4_params']))
            corners = np.asarray(geo['geo_product_corners']).reshape(4, 2)
            # KNMI order: lower-left, upper-left, upper-right, lower-right.
            x0, y0 = proj(*corners[1])
            dx, dy = float(scalar(geo['geo_pixel_size_x'])), float(scalar(geo['geo_pixel_size_y']))
            if not (0.99 < dx < 1.01 and -1.01 < dy < -0.99):
                raise ValueError('Unexpected kilometre pixel spacing')
            # Check all four corners, preventing accidental axis/order changes.
            for corner, col, row in [(corners[0],0,rows),(corners[2],cols,0),(corners[3],cols,rows)]:
                x, y = proj(*corner)
                if abs(x-(x0+col*dx)) > .05 or abs(y-(y0+row*dy)) > .05:
                    raise ValueError('Projection and grid corners disagree')
            issued = timestamp(f['overview'].attrs['product_datetime_start'])
            dates, arrays = [], []
            for index in range(1, 26):
                image = f[f'image{index}']
                if text(image.attrs['image_geo_parameter']) not in ('ACCUMULATION_[MM]', 'PRECIP_[MM]'):
                    raise ValueError('Expected five-minute accumulation in mm')
                date = timestamp(image.attrs['image_datetime_valid'])
                if date != issued + timedelta(minutes=5*(index-1)):
                    raise ValueError('Unexpected native forecast timeline')
                raw = image['image_data'][:]
                if raw.shape != (rows, cols) or raw.dtype.kind != 'u':
                    raise ValueError('Unexpected image layout')
                # Forecast images share image1 calibration when absent locally.
                calibration = (image['calibration'] if 'calibration' in image else f['image1/calibration']).attrs
                formula = text(calibration['calibration_formulas'])
                match = re.fullmatch(r'GEO=([0-9.eE+-]+)\*PV([+-][0-9.eE+-]+)', formula)
                if not match:
                    raise ValueError('Unsupported calibration; never eval source text')
                scale, offset = map(float, match.groups())
                if not math.isclose(scale, .01) or not math.isclose(offset, 0):
                    raise ValueError('Unverified accumulation calibration')
                missing = int(scalar(calibration['calibration_missing_data']))
                outside = int(scalar(calibration['calibration_out_of_image']))
                values = raw.astype(np.float32)*scale+offset
                values[(raw == missing) | (raw == outside)] = np.nan
                dates.append(date); arrays.append(values)
            if timestamp(f['overview'].attrs['product_datetime_end']) != dates[-1]:
                raise ValueError('Invalid forecast end time')
            return cls(issued, dates, np.stack(arrays), proj, x0, y0, dx, dy)

    def cell(self, lat, lon):
        if not math.isfinite(lat) or not math.isfinite(lon) or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError('Invalid coordinate')
        # V1 region admission is deliberately Dutch; valid cell data is also required.
        if not (50.7 <= lat <= 53.7 and 3.2 <= lon <= 7.3):
            raise ValueError('Outside V1 service region')
        x, y = self.projection(lon, lat)
        col, row = math.floor((x-self.origin_x)/self.pixel_x), math.floor((y-self.origin_y)/self.pixel_y)
        if not (0 <= row < self.amounts.shape[1] and 0 <= col < self.amounts.shape[2]):
            raise ValueError('Outside radar grid')
        return row, col

    def forecast(self, lat, lon, fetched_at):
        row, col = self.cell(lat, lon)
        values = self.amounts[:, row, col]
        if not np.isfinite(values).any():
            raise ValueError('No usable radar coverage at this location')
        intervals = []
        # Valid timestamps end five-minute accumulation intervals. +0 is the
        # initial observed accumulation; +120 ends the last forecast interval.
        for date, raw in zip(self.dates, values):
            amount = round(float(raw), 5) if np.isfinite(raw) else None
            intervals.append(dict(start=iso(date-timedelta(minutes=5)), end=iso(date),
                                  amountMM=amount, intensityMMPerHour=None if amount is None else round(amount*12, 5)))
        return dict(latitude=lat, longitude=lon, source='KNMI', kind='radar', issuedAt=iso(self.issued_at),
                    fetchedAt=iso(fetched_at), validUntil=iso(self.dates[-1]), resolutionMinutes=5,
                    attribution='KNMI · CC BY 4.0 · verwerkt door Juvita',
                    attributionURL='https://dataplatform.knmi.nl/dataset/radar-forecast-2-0', intervals=intervals)
