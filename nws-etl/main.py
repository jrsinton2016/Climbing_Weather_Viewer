#########################################
#### Author: Jack Sinton
#### Contact: jrsinton2016@gmail.com
#### Creation Date: 1/25/2026
#########################################

import boto3
import Climbing_Weather_Data

def get_param(name):
    ssm = boto3.client('ssm', region_name='us-east-1')
    return ssm.get_parameter(Name=name, WithDecryption=True)['Parameter']['Value']

def lambda_handler(event, context):
    print('\nBEGIN NWS ETL\n')
    user = get_param('/nws-etl/ARCGIS_USERNAME')
    pwd  = get_param('/nws-etl/ARCGIS_PASSWORD')

    my_connection = Climbing_Weather_Data.Connection(user, pwd)
    area_df = my_connection.climbing_area_layer.query().sdf
    print("COMPLETED CONNECTION\n")

    print('READING ALL WEATHER DATA')
    weather = Climbing_Weather_Data.Weather_Reader(area_df, 'OBJECTID', 'LATITUDE', 'LONGITUDE')
    print("COMPLETED READ ALL WEATHER DATA\n")

    print(f'\tLength of current weather dataframe: {len(weather.current_df)}')
    print(f'\tLength of forecast weather dataframe: {len(weather.forecast_df)}')
    print(f'\tLength of station dataframe: {len(weather.weather_station_df)}')
    print(f'\tLength of leader line dataframe: {len(weather.leader_line_df)}\n')

    print('PUSHING DATA TO AGOL')

    cw1, cw2 = my_connection.update_current_weather_layer(weather.current_df)
    fw1, fw2 = my_connection.update_forecast_weather_layer(weather.forecast_df)
    ws1, ws2 = my_connection.update_weather_station_layer(weather.weather_station_df)
    ll1, ll2 = my_connection.update_leader_lines_layer(weather.leader_line_df)


    cw1_success = [val['success'] for val in cw1['deleteResults']]
    fw1_success = [val['success'] for val in fw1['deleteResults']]
    ws1_success = [val['success'] for val in ws1['deleteResults']]
    ll1_success = [val['success'] for val in ll1['deleteResults']]
    cw2_success = [val['success'] for val in cw2['addResults']]
    fw2_success = [val['success'] for val in fw2['addResults']]
    ws2_success = [val['success'] for val in ws2['addResults']]
    ll2_success = [val['success'] for val in ll2['addResults']]


    print(f'\tCURRENT WEATHER DELETE - \tSuccess: {len([val for val in cw1_success if val == True])}\tFailed: {len([val for val in cw1_success if val == False])}')
    print(f'\tCURRENT WEATHER ADD - \t\tSuccess: {len([val for val in cw2_success if val == True])}\tFailed: {len([val for val in cw2_success if val == False])}')

    print(f'\tFUTURE WEATHER DELETE - \tSuccess: {len([val for val in fw1_success if val == True])}\tFailed: {len([val for val in fw1_success if val == False])}')
    print(f'\tFUTURE WEATHER ADD - \t\tSuccess: {len([val for val in fw2_success if val == True])}\tFailed: {len([val for val in fw2_success if val == False])}')

    print(f'\tWEATHER STATION DELETE - \tSuccess: {len([val for val in ws1_success if val == True])}\tFailed: {len([val for val in ws1_success if val == False])}')
    print(f'\tWEATHER STATION ADD - \t\tSuccess: {len([val for val in ws2_success if val == True])}\tFailed: {len([val for val in ws2_success if val == False])}')

    print(f'\tLEADER LINE DELETE - \t\tSuccess: {len([val for val in ll1_success if val == True])}\tFailed: {len([val for val in ll1_success if val == False])}')
    print(f'\tLEADER LINE ADD - \t\tSuccess: {len([val for val in ll2_success if val == True])}\tFailed: {len([val for val in ll2_success if val == False])}')
    
    print("COMPLETED PUSH\n")

    print("COMPLETE")

    return {"statusCode": 200, "body": "ETL complete"}