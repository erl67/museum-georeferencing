from geodata import *
park='https://services1.arcgis.com/fBc8EJBxQRMcHlei/arcgis/rest/services/NPS_Land_Resources_Division_Boundary_and_Tract_Data_Service/FeatureServer/'
if __name__=='__main__':
 try:
  q=query(park,2,"UNIT_CODE='AGFO'",'*','Agate')
  print(len(q['features']),q['features'][0]['properties'])
 except Exception as e:print(e)
 for url,p in [('https://www.govinfo.gov/content/pkg/STATUTE-39/pdf/STATUTE-39-Pg1752-2.pdf','historical_maps/Dinosaur1915.pdf'),('https://irma.nps.gov/DataStore/FileSource/Get/2278685?filename=kottkamp_etal_2020_AGFO_PRMP_public.pdf','excavation_maps/Agate2020.pdf')]:
  try:fetch(url,p)
  except Exception as e:print(e)
