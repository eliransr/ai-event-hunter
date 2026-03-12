from datetime import datetime
import json

def main(input_data):
    """
    Generate Bright Data SERP API query payloads by combining:
    - Keywords (from keyword_rows)
    - Regions/Cities (from region_data)
    - Years (current + next year)

    Supports:
    - Regions with cities: query = "keyword City, Country"
    - Regions without cities: query = "keyword Country"

    Designed for Workato "Run Python" action.
    """

    log_messages = []

    try:
        # ===========================================
        # 0. PARSE INPUT
        # ===========================================

        log_messages.append("Raw input_data type: {}".format(type(input_data).__name__))

        if isinstance(input_data, str):
            try:
                input_data = json.loads(input_data)
            except:
                pass

        if not isinstance(input_data, dict):
            return {
                "success": False,
                "error": "input_data must be a dictionary, got: {}".format(type(input_data).__name__),
                "total_queries": 0,
                "unique_keywords_count": 0,
                "unique_keywords": [],
                "regions_count": 0,
                "regions_with_cities": 0,
                "regions_country_only": 0,
                "total_cities": 0,
                "years": [],
                "serp_payloads": [],
                "log": "\n".join(log_messages)
            }

        log_messages.append("input_data keys: {}".format(list(input_data.keys())))

        # ===========================================
        # 1. DYNAMIC YEAR CALCULATION
        # ===========================================
        current_year = datetime.now().year
        years = [current_year, current_year + 1]

        # ===========================================
        # 2. PROCESS KEYWORDS
        # ===========================================

        keyword_rows = (
            input_data.get('keyword_rows') or
            input_data.get('keywords') or
            []
        )

        if isinstance(keyword_rows, str):
            try:
                keyword_rows = json.loads(keyword_rows)
            except:
                keyword_rows = []

        if isinstance(keyword_rows, dict):
            keyword_rows = keyword_rows.get('rows', [])

        log_messages.append("keyword_rows type: {}, count: {}".format(
            type(keyword_rows).__name__,
            len(keyword_rows) if isinstance(keyword_rows, list) else 0
        ))

        keywords_set = set()
        for row in keyword_rows:
            if isinstance(row, dict):
                keyword = (
                    row.get('keyword') or
                    row.get('target') or
                    row.get('query') or
                    ''
                )
                keyword = keyword.strip() if keyword else ''
                if keyword:
                    keywords_set.add(keyword)
            elif isinstance(row, str):
                keyword = row.strip()
                if keyword:
                    keywords_set.add(keyword)

        unique_keywords = sorted(list(keywords_set))
        log_messages.append("Unique keywords: {}".format(unique_keywords))

        # ===========================================
        # 3. PROCESS REGIONS
        # ===========================================

        region_list = (
            input_data.get('region_data') or
            input_data.get('region_list') or
            input_data.get('list_items') or
            input_data.get('regions') or
            []
        )

        if isinstance(region_list, str):
            try:
                region_list = json.loads(region_list)
            except:
                region_list = []

        if isinstance(region_list, dict):
            region_list = (
                region_list.get('list_items') or
                region_list.get('rows') or
                region_list.get('regions') or
                region_list.get('data') or
                []
            )

        log_messages.append("region_list type: {}, count: {}".format(
            type(region_list).__name__,
            len(region_list) if isinstance(region_list, list) else 0
        ))

        processed_regions = []
        total_cities = 0
        country_only_count = 0

        if isinstance(region_list, list):
            for idx, region in enumerate(region_list):
                if not isinstance(region, dict):
                    log_messages.append("Skipping region {}: not a dict".format(idx))
                    continue

                country = region.get('country', '')
                country = country.strip() if country else ''

                gl = region.get('gl', '')
                gl = gl.strip().lower() if gl else ''

                hl = region.get('hl', 'en')
                hl = hl.strip().lower() if hl else 'en'

                cities_raw = region.get('cities', [])

                if isinstance(cities_raw, str):
                    cities_raw = [c.strip() for c in cities_raw.split(',')]

                cities = []
                for city in cities_raw:
                    if city and isinstance(city, str):
                        cleaned = city.strip()
                        if cleaned:
                            cities.append(cleaned)

                if country:
                    if cities:
                        log_messages.append("Region '{}': {} cities found (city-level search)".format(country, len(cities)))
                        processed_regions.append({
                            'country': country,
                            'cities': cities,
                            'gl': gl,
                            'hl': hl,
                            'has_cities': True
                        })
                        total_cities += len(cities)
                    else:
                        log_messages.append("Region '{}': No cities (country-level search)".format(country))
                        processed_regions.append({
                            'country': country,
                            'cities': [],
                            'gl': gl,
                            'hl': hl,
                            'has_cities': False
                        })
                        country_only_count += 1

        log_messages.append("Processed {} regions: {} with cities, {} country-only".format(
            len(processed_regions),
            len(processed_regions) - country_only_count,
            country_only_count
        ))

        # ===========================================
        # 4. GENERATE PERMUTATIONS
        # ===========================================
        serp_payloads = []

        for region in processed_regions:
            country = region['country']
            gl = region['gl']
            hl = region['hl']

            if region['has_cities']:
                for city in region['cities']:
                    for keyword in unique_keywords:
                        location_string = "{}, {}".format(city, country)
                        query_string = "{} {}".format(keyword, location_string)

                        payload = {
                            "query": query_string,
                            "country_code": gl,
                            "language_code": hl,
                            "results_count": 10,
                            "metadata": {
                                "keyword": keyword,
                                "city": city,
                                "country": country,
                                "location": location_string,
                                "search_type": "city"
                            }
                        }

                        serp_payloads.append(payload)
            else:
                for keyword in unique_keywords:
                    location_string = country
                    query_string = "{} {}".format(keyword, location_string)

                    payload = {
                        "query": query_string,
                        "country_code": gl,
                        "language_code": hl,
                        "results_count": 10,
                        "metadata": {
                            "keyword": keyword,
                            "city": None,
                            "country": country,
                            "location": location_string,
                            "search_type": "country"
                        }
                    }

                    serp_payloads.append(payload)

        log_messages.append("Generated {} SERP payloads".format(len(serp_payloads)))

        # ===========================================
        # 5. BUILD OUTPUT
        # ===========================================
        return {
            "success": True,
            "total_queries": len(serp_payloads),
            "unique_keywords_count": len(unique_keywords),
            "unique_keywords": unique_keywords,
            "regions_count": len(processed_regions),
            "regions_with_cities": len(processed_regions) - country_only_count,
            "regions_country_only": country_only_count,
            "total_cities": total_cities,
            "years": years,
            "serp_payloads": serp_payloads,
            "log": "\n".join(log_messages)
        }

    except Exception as e:
        log_messages.append("ERROR: {}".format(str(e)))
        return {
            "success": False,
            "error": str(e),
            "total_queries": 0,
            "unique_keywords_count": 0,
            "unique_keywords": [],
            "regions_count": 0,
            "regions_with_cities": 0,
            "regions_country_only": 0,
            "total_cities": 0,
            "years": [],
            "serp_payloads": [],
            "log": "\n".join(log_messages)
        }
