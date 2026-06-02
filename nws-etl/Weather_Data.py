#########################################
#### Author: Jack Sinton
#### Contact: jrsinton2016@gmail.com
#### Creation Date: 1/21/2026
#########################################

import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
from typing import Literal
import warnings


class NWS_Response(object):
    def __init__(self,
                 latitude,
                 longitude,
                 errors = Literal['Raise','Warn','Ignore']):
        self.latitude = latitude
        self.longitude = longitude
        self._errors = errors

        self._validate_error_mode()

        self.url = f"https://forecast.weather.gov/MapClick.php?lat={self.latitude}&lon={self.longitude}&unit=0&lg=english&FcstType=dwml"
        self.response = None

        self.xml_root = None

        self.call_nws_station()
        self.parse_xml()



    def _validate_error_mode(self):
        if self._errors.lower() not in ['raise','warn','ignore']:
            raise ValueError('Error mode must be one of [Raise, Warn, Ignore]')
        else:
            self._errors = self._errors.lower()
        
    
    def call_nws_station(self):
        try:
            # Fetch the XML content from the URL
            self.response = requests.get(self.url)
            self.response.raise_for_status()  # Raise an error for bad status codes

        except requests.exceptions.RequestException as e:
            if self._errors == 'warn':
                warnings.warn(f'Suppressing the following requests error {e}')
            elif self._errors == 'ignore':
                pass
            else:
                raise requests.exceptions.RequestException(e)
            
            self.response = None



    def parse_xml(self):
        try:
            self.xml_root = ET.fromstring(self.response.content)

        except ET.ParseError as e:
            if self._errors == 'warn':
                warnings.warn(f'Suppressing the following xml-parsing error {e}')
            elif self._errors == 'ignore':
                pass
            else:
                raise requests.exceptions.RequestException(e)
            
            self.xml_root = None
            

    def _suppressed_error_response(self):
        pass


class Station_Parser(object):
    def __init__(self, xml_root):
        self.xml_root = xml_root

        try:
            self.nws_source = self.xml_root.findall('.//*[@type = "forecast"]/moreWeatherInformation')[0].text
        except:
            self.nws_source = None

        try:
            self.search_location = self.xml_root.findall('.//*[@type = "forecast"]/location/area-description')[0].text
        except:
            self.search_location = None

        try:
            self.search_lat = float(self.xml_root.findall('.//*[@type = "forecast"]/location/point')[0].attrib['latitude'])
        except:
            self.search_lat = np.nan

        try:
            self.search_long = float(self.xml_root.findall('.//*[@type = "forecast"]/location/point')[0].attrib['longitude'])
        except:
            self.search_long = np.nan

        try:
            self.search_elevation = float(self.xml_root.findall('.//*[@type = "forecast"]/location/height')[0].text)
        except:
            self.search_elevation = np.nan

        try:
            self.station_location = self.xml_root.findall('.//*[@type = "current observations"]/location/area-description')[0].text
        except:
            self.station_location = None

        try:
            self.station_lat = float(self.xml_root.findall('.//*[@type = "current observations"]/location/point')[0].attrib['latitude'])
        except:
            self.station_lat = np.nan
        
        try:
            self.station_long = float(self.xml_root.findall('.//*[@type = "current observations"]/location/point')[0].attrib['longitude'])
        except:
            self.station_long = np.nan

        try:
            self.station_elevation = float(self.xml_root.findall('.//*[@type = "current observations"]/location/height')[0].text)
        except:
            self.station_elevation = np.nan

        try:
            obs_time_local = datetime.fromisoformat(self.xml_root.findall('.//*[@type = "current observations"]/time-layout/start-valid-time')[0].text)
            obs_time_utc = obs_time_local.astimezone(timezone.utc)
            self.obs_time = obs_time_utc.replace(tzinfo= None)
        except:
            self.obs_time = None


class Current_Weather_Parser(object):
    def __init__(self, xml_root):
        self.xml_root = xml_root

        try:
            self.obs_temp = float(self.xml_root.findall('.//*[@type = "current observations"]/parameters/*[@type = "apparent"]/value')[0].text)
        except:
            self.obs_temp = np.nan

        try:
            self.obs_humid = float(self.xml_root.findall('.//*[@type = "current observations"]/parameters/humidity/value')[0].text)
        except:
            self.obs_humid = np.nan

        try:
            self.obs_summary = self.xml_root.findall('.//*[@type = "current observations"]/parameters/weather/weather-conditions')[0].attrib['weather-summary']
        except:
            self.obs_summary = None

        try:
            self.obs_icon = self.xml_root.findall('.//*[@type = "current observations"]/parameters/conditions-icon/icon-link')[0].text
        except:
            self.obs_icon = None


class Future_Weather_Parser(object):
    def __init__(self, xml_root):
        self.xml_root = xml_root

        self.time_layout_dict = {}

        self.max_temp_forecast = None
        self.min_temp_forecast = None
        self.precip_forecast = None
        self.summary_forecast = None
        self.icon_forecast = None
        self.detail_forecast = None

        try:
            self.parse_time_layouts()
            self.parse_weather_data()
        except:
            pass


    def parse_time_layouts(self):
        for item in self.xml_root.findall('.//*[@type = "forecast"]/time-layout'):
            time_layout = None
            list_1 = []
            for child in item:
                if child.tag == 'layout-key':
                    time_layout = child.text
                if child.tag == 'start-valid-time':
                    time_local = datetime.fromisoformat(child.text)

                    # # If there is an issue with the DST switch, this may help
                    # time_cst = time_local.astimezone(timezone(timedelta(hours= -6)))
                    # time_cst_naive = time_cst.replace(tzinfo= None)

                    list_1 += [time_local]

            self.time_layout_dict[time_layout] = list_1


    def parse_weather_data(self):
        max_temp_list = []
        min_temp_list = []
        precip_list = []
        summary_list = []
        icon_list = []
        long_forecast_list = []

        max_temp_layout = None
        min_temp_layout = None
        precip_layout = None
        summary_layout = None
        icon_layout = None
        long_forecast_layout = None

        for item in self.xml_root.findall('.//*[@type = "forecast"]/parameters')[0]:
            tag1 = item.tag
            attrib1 = item.attrib
            text1 = item.text

            if (tag1 == 'temperature'):
                if attrib1['type'] == 'minimum':
                    min_temp_layout = attrib1['time-layout']
                    for child in item:
                        if child.tag == 'value':
                            try:
                                val = float(child.text)
                            except:
                                val = np.nan
                            min_temp_list += [val]

                if attrib1['type'] == 'maximum':
                    max_temp_layout = attrib1['time-layout']
                    for child in item:
                        if child.tag == 'value':
                            try:
                                val = float(child.text)
                            except:
                                val = np.nan
                            max_temp_list += [val]

            if (tag1 == 'probability-of-precipitation'):
                precip_layout = attrib1['time-layout']
                for child in item:
                    if child.tag == 'value':
                        if child.text is not None:
                            try:
                                val = float(child.text)
                            except:
                                val = np.nan
                            precip_list += [val]
                        else:
                            precip_list += [0]
                    
            if (tag1 == 'weather'):
                summary_layout = attrib1['time-layout']
                for child in item:
                    if child.tag == 'weather-conditions':
                        summary_list += [child.attrib['weather-summary']]

            if (tag1 == 'conditions-icon'):
                icon_layout = attrib1['time-layout']
                for child in item:
                    if child.tag == 'icon-link':
                        icon_list += [child.text]


            if (tag1 == 'wordedForecast'):
                long_forecast_layout = attrib1['time-layout']
                for child in item:
                    if child.tag == 'text':
                        long_forecast_list += [child.text]


        self.max_temp_forecast = Forecast_Data(max_temp_list, self.time_layout_dict[max_temp_layout])
        self.min_temp_forecast = Forecast_Data(min_temp_list, self.time_layout_dict[min_temp_layout])
        self.precip_forecast = Forecast_Data(precip_list, self.time_layout_dict[precip_layout])
        self.summary_forecast = Forecast_Data(summary_list, self.time_layout_dict[summary_layout])
        self.icon_forecast = Forecast_Data(icon_list, self.time_layout_dict[icon_layout])
        self.detail_forecast = Forecast_Data(long_forecast_list, self.time_layout_dict[long_forecast_layout])


class Forecast_Data(object):
    def __init__(self, values, date_times):
        self.values = values
        self.date_times = date_times


class Weather_DataFrame(object):
    def __init__(self, xml_root, mode: Literal['Forecast','Current']):
        self.df = None
        self.xml_root= xml_root
        self.mode = mode

        if self.mode.lower() == 'forecast':
            self._create_forecast_dataframe(self.xml_root)

        elif self.mode.lower() == 'current':
            self._create_current_dataframe(self.xml_root)

        else:
            raise ValueError("Mode must be either 'Forecast' or 'Current'")


    def _create_current_dataframe(self,xml_root):
        current_weather = Current_Weather_Parser(xml_root)

        self.df = pd.DataFrame({'Temp': [current_weather.obs_temp], 
                               'Humidity': [current_weather.obs_humid],
                               'Summary': [current_weather.obs_summary],
                               'Icon': [current_weather.obs_icon]})
        
        self._add_station_data(xml_root)


    def _create_forecast_dataframe(self, xml_root):
        future_weather = Future_Weather_Parser(xml_root)

        entries = {'Max_Temp': future_weather.max_temp_forecast,
                   'Min_Temp': future_weather.min_temp_forecast,
                   'Precip_Chance': future_weather.precip_forecast,
                   'Summary': future_weather.summary_forecast,
                   'Icon': future_weather.icon_forecast,
                   'Detail': future_weather.detail_forecast}
        
        for entry in entries:
            df1 = pd.DataFrame({entry: (entries[entry]).values, 'DateTime': (entries[entry]).date_times})
            if self.df is None:
                self.df = df1

            else:
                self.df = pd.merge(left = self.df, right= df1, how = 'outer', on = 'DateTime')

        self.df = self.df.sort_values('DateTime')
        self.df['DateTime'] = self.df['DateTime'].fillna(pd.NaT)
        self.df['Date'] = self.df['DateTime'].dt.date
        self.df.drop(['DateTime'], axis= 1)

        self._split_day_night_data()

        self._add_station_data(xml_root)


    def _add_station_data(self, xml_root):
        station_data = Station_Parser(xml_root)

        self.df['Station'] = station_data.station_location
        self.df['Station_Latitude'] = station_data.station_lat
        self.df['Station_Longitude'] = station_data.station_long
        self.df['Station_Elevation'] = station_data.station_elevation
        self.df['Search_Location'] = station_data.search_location
        self.df['Search_Latitude'] = station_data.search_lat
        self.df['Search_Longitude'] = station_data.search_long
        self.df['Search_Elevation'] = station_data.search_elevation
        self.df['Forecast_Source'] = station_data.nws_source
        self.df['Download_DateTime_UTC'] = station_data.obs_time

        self.df['Download_DateTime_UTC'] = self.df['Download_DateTime_UTC'].fillna(pd.NaT)


    def _split_day_night_data(self):
        if 'Max_Temp' not in self.df.columns or 'Min_Temp' not in self.df.columns:
            return

        day_df = self.df[self.df['Max_Temp'].isna() == False].copy()
        night_df = self.df[self.df['Min_Temp'].isna() == False].copy()

        day_df = day_df.rename({'Precip_Chance': 'Precip_Chance_Day',
                                'Summary': 'Summary_Day',
                                'Icon': 'Icon_Day',
                                'Detail': 'Detail_Day'},
                                axis= 1)

        night_df = night_df.rename({'Precip_Chance': 'Precip_Chance_Night',
                                'Summary': 'Summary_Night',
                                'Icon': 'Icon_Night',
                                'Detail': 'Detail_Night'},
                                axis= 1)

        day_df = day_df.drop(['DateTime','Min_Temp'],axis= 1)
        night_df = night_df.drop(['DateTime',"Max_Temp"],axis= 1)

        self.df = pd.merge(left= day_df, right= night_df, how='outer',on='Date')

        self.df = self.df.sort_values('Date')


if __name__ == "__main__":
    response = NWS_Response(33.284095647691004, -98.6103254343364, 'Raise')
    root = response.xml_root

    forecast_df = Weather_DataFrame(root, 'forecast').df
    print(forecast_df.head())
    forecast_df.to_clipboard()

    current_df = Weather_DataFrame(root, 'current').df
    print(current_df.head())
    # current_df.to_clipboard()