#########################################
#### Author: Jack Sinton
#### Contact: jrsinton2016@gmail.com
#### Creation Date: 1/25/2026
#########################################


import pandas as pd
import numpy as np
from arcgis.gis import GIS
from arcgis.features import FeatureSet, GeoAccessor
from arcgis.geometry import Polyline
from geopy.distance import geodesic
import warnings
warnings.filterwarnings("ignore", category=FutureWarning)

import Weather_Data


class Connection(object):
    def __init__(self, user, pwd):
        self.gis = GIS("https://www.arcgis.com", user, pwd)
        self.climbing_area_layer = self.gis.content.get('77405764ff3343cc82ae0075f422cb80').layers[0]
        self.weather_station_layer = self.gis.content.get('67dd9de4ce8645d0abf5cc696eff5f8f').layers[0]
        self.leader_lines_layer = self.gis.content.get('fc5819ffd85c42ee9de6a482e9b7ed3e').layers[0]
        self.current_weather_layer = self.gis.content.get('69a1504c484c4b7f8586dbedc7686b3c').layers[0]
        self.forecast_weather_layer = self.gis.content.get('82f752b80dd64d249a2cb420a9e85e40').layers[0]


    def _update_layer(self, target_layer, new_sdf):
        existing_sdf = target_layer.query().sdf
        

        # Projecting is in-place, so do not set an sdf = sdf.spatial.project
        # That would only return a true/false statement
        # project_result = new_sdf.spatial.project(target_layer.properties.extent['spatialReference'])
        # if project_result == False:
        #     raise ValueError('Unable to project the new spatial dataframe to the same projection as the target layer')

        # Delete existing data
        if len(existing_sdf) > 0:
            existing_oids = list(existing_sdf['OBJECTID'].unique())
            delete_result = target_layer.edit_features(deletes = existing_oids)
        else:
            delete_result = {'addResults': [], 'updateResults': [], 'deleteResults': [{'objectId': None, 'uniqueId': None, 'globalId': None, 'success': None}]}

        new_sdf = new_sdf.replace({np.nan: None, pd.NaT: None, pd.NA: None})
        add_features = FeatureSet.from_dataframe(new_sdf).features
        add_result = target_layer.edit_features(adds = add_features)

        # update_sdf = new_sdf[new_sdf['OBJECTID'].isin(existing_oids)].copy()
        # add_sdf = new_sdf[new_sdf['OBJECTID'].isin(existing_oids) == False].copy()

        
        # if len(update_sdf) > 0:
        #     update_features = FeatureSet.from_dataframe(update_sdf).features
        #     update_result = target_layer.edit_features(updates = update_features)
        # else:
        #     update_result = 'No rows to update'

        # if len(add_sdf) > 0:
        #     add_features = FeatureSet.from_dataframe(add_sdf).features
        #     add_result = target_layer.edit_features(adds = add_features)
        # else:
        #     add_result = 'No rows to add'

        return delete_result, add_result


    def update_weather_station_layer(self, new_sdf):     
        # try:
        update_result, add_result = self._update_layer(self.weather_station_layer, new_sdf)
        return update_result, add_result
        # except Exception as e:
        #     return e, None
    
    def update_leader_lines_layer(self, new_sdf):
        # try:
        update_result, add_result = self._update_layer(self.leader_lines_layer, new_sdf)
        return update_result, add_result
        # except Exception as e:
        #     return e, None
    
    def update_current_weather_layer(self, new_sdf):
        # try:
        update_result, add_result = self._update_layer(self.current_weather_layer, new_sdf)
        return update_result, add_result
        # except Exception as e:
        #     return e, None
    
    def update_forecast_weather_layer(self, new_sdf):
        # try:
        update_result, add_result = self._update_layer(self.forecast_weather_layer, new_sdf)
        return update_result, add_result
        # except Exception as e:
        #     return e, None


class Weather_Reader(object):
    def __init__(self, site_df: pd.DataFrame, crag_id_field, lat_field, long_field):
        self.site_df = site_df
        self.crag_id_field = crag_id_field
        self.lat_field = lat_field
        self.long_field = long_field

        self.current_df = None
        self.forecast_df = None
        self.weather_station_df = None
        self.leader_line_df = None

        self._iterate_sites()
        self._create_station_df()
        self._create_leader_line_df()

    def _iterate_sites(self):
        for idx, row in self.site_df.iterrows():
            try:
                print(f'\t{row["Climbing_Area"]}')
            except:
                pass
            site_response_root = Weather_Data.NWS_Response(row[self.lat_field], row[self.long_field], 'Warn').xml_root

            site_forecast_df = Weather_Data.Weather_DataFrame(site_response_root, 'Forecast').df
            site_current_df = Weather_Data.Weather_DataFrame(site_response_root, 'Current').df

            site_forecast_df[self.crag_id_field] = row[self.crag_id_field]
            site_current_df[self.crag_id_field] = row[self.crag_id_field]

            if self.forecast_df is None:
                self.forecast_df = site_forecast_df
            else:
                self.forecast_df = pd.concat([self.forecast_df, site_forecast_df], ignore_index= True)

            if self.current_df is None:
                self.current_df = site_current_df
            else:
                self.current_df = pd.concat([self.current_df, site_current_df], ignore_index= True)

        self.forecast_df = pd.merge(left = self.site_df, right = self.forecast_df, on= self.crag_id_field)
        self.current_df = pd.merge(left = self.site_df, right = self.current_df, on= self.crag_id_field)

        self.current_df = self.current_df.reset_index(drop = True)
        self.current_df['OBJECTID'] = self.current_df.index
        
        self.forecast_df = self.forecast_df.reset_index(drop = True)
        self.forecast_df['OBJECTID'] = self.forecast_df.index

        self.forecast_df['Date'] = pd.to_datetime(self.forecast_df['Date']).dt.strftime('%Y-%m-%d')

        self.forecast_df = self._add_eastern_time_string(self.forecast_df)
        self.current_df = self._add_eastern_time_string(self.current_df)


    def _add_eastern_time_string(self, df):
        df["Download_DateTime_ET_String"] = (pd.to_datetime(df["Download_DateTime_UTC"]) # ensure datetime
                                            .dt.tz_localize("UTC") # tell pandas it's UTC
                                            .dt.tz_convert("America/New_York") # apply DST rules
                                            .dt.strftime("%Y-%m-%d %H:%M:%S") # format as string
                                            )
        
        return df
    

    def _make_line(self,start_lat, start_long, end_lat, end_long, sr= 4326):
        return Polyline({
            "paths": [[
                [start_long, start_lat],
                [end_long, end_lat]
            ]],
            "spatialReference": {"wkid": sr}
        })
    

    def _create_station_df(self):
        non_spatial_station_df = self.current_df[['OBJECTID',
                                                    'Station',
                                                    'Station_Latitude',
                                                    'Station_Longitude']].copy()
        
        self.weather_station_df = GeoAccessor.from_xy(non_spatial_station_df,
                                                      x_column= 'Station_Longitude',
                                                      y_column= 'Station_Latitude')

        self.weather_station_df = self.weather_station_df.reset_index(drop = True)
        self.weather_station_df['OBJECTID'] = self.weather_station_df.index


    def _create_leader_line_df(self):
        non_spatial_station_df = self.current_df[['OBJECTID',
                                                'Station',
                                                'Station_Latitude',
                                                'Station_Longitude',
                                                'Station_Elevation',
                                                'Climbing_Area',
                                                'LATITUDE',
                                                'LONGITUDE',
                                                'Search_Elevation']].copy()
        
        non_spatial_station_df["SHAPE"] = non_spatial_station_df.apply(lambda row: self._make_line(row['Station_Latitude'],
                                                                                                   row['Station_Longitude'],
                                                                                                   row['LATITUDE'],
                                                                                                   row['LONGITUDE']), axis=1)
        non_spatial_station_df['elevation_difference'] = non_spatial_station_df['Search_Elevation'] - non_spatial_station_df['Station_Elevation']
        non_spatial_station_df['length_miles'] = non_spatial_station_df.apply(lambda row: geodesic((row['Station_Latitude'], row['Station_Longitude']), 
                                                                                                    (row['LATITUDE'], row['LONGITUDE'])).miles, axis=1)

        self.leader_line_df = GeoAccessor.from_df(non_spatial_station_df, geometry_column="SHAPE")

        self.leader_line_df = self.leader_line_df.reset_index(drop = True)
        self.leader_line_df['OBJECTID'] = self.leader_line_df.index

            

