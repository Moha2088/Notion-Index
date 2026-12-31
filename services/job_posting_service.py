from notion_client import AsyncClient
from models.job_posting import JobPosting
from config.logger import logger
import os
import sys
from services.messaging_service import send_message
from itertools import islice

NOTION_INTEGRATION_SECRET = os.getenv("NOTION_INTEGRATION_SECRET")
NOTION_DB_ID = os.getenv("NOTION_DB_ID")
NOTION_DATA_SOURCE_ID = os.getenv("NOTION_DATA_SOURCE_ID")
NOTION_DB_URL = os.getenv("NOTION_DB_URL")

if NOTION_INTEGRATION_SECRET is None or NOTION_DB_ID is None or NOTION_DATA_SOURCE_ID is None:
    logger.critical("secrets are missing!")
    sys.exit(1)

notionClient = AsyncClient(auth=NOTION_INTEGRATION_SECRET)

async def create_job_posting_page(job_posting: JobPosting):
    position, company_name, job_posting_url, search_query, region = job_posting.position, job_posting.company_name, job_posting.job_posting_link, job_posting.search_query, job_posting.region
    
    logger.info("Job Posting scraped: %s", job_posting.position) 

    latest_job_pages = await get_latest_job_posting_pages()

    if is_duplicate(latest_job_pages, company_name, position):
        return

    await notionClient.pages.create(
        parent={"database_id": NOTION_DB_ID},
        properties={
            "Position": {
                "title": [
                    {
                        "text": {
                            "content": position,
                            
                        }
                    }
                ]
            },

            "Company": {
                "type": "rich_text",
                "rich_text": [
                    {
                        "text": {
                            "content": company_name
                        }
                    }
                ]
            },

            "JobPostingLink": {
                "type": "url",
                "url": job_posting_url
            },
            
            "SearchQuery": {
                "type": "rich_text",
                "rich_text": [
                    {
                        "text": {
                            "content": f'{search_query} | {region}'
                        }
                    }
                ]
            }
        },
        icon={
            "type": "emoji",
            "emoji": "💼"
        }
    )

    send_message(f'New job_posting has been scraped:\nPosition: {position}\nCompany: {company_name}\n\nUrl: {NOTION_DB_URL}')


async def get_latest_job_posting_pages():
    response =  await notionClient.data_sources.query(NOTION_DATA_SOURCE_ID)
    pages_list: list = response['results']
    recent_pages = sort_list(pages_list=pages_list, take_count=30)
    return recent_pages

def sort_list(pages_list: list, take_count: int) -> list:
    logger.info("Take Count is: %s", take_count)
    sorted_list = sorted(pages_list, key=lambda page: page["created_time"])
    reversed_sorted_list = sorted_list[::-1]
    recent_pages = list(islice(reversed_sorted_list, take_count))
    return recent_pages

def is_duplicate(pages: list, company_name: str, position: str) -> bool:
    for page in pages:
        old_company_name = page["properties"]["Company"]["rich_text"][0]["text"]["content"]
        old_position = page["properties"]["Position"]["title"][0]["text"]["content"]

        if old_company_name == company_name and old_position == position:
            logger.error("Duplicate detected\n\nCompany: %s, Position: %s", company_name, position)
            return True

    return False