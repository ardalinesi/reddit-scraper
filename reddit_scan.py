#!/usr/bin/env python3
# Shebang line to allow direct execution on Unix-like systems

# Import the argparse module for command-line argument parsing
import argparse
# Import the json module for reading the config file
import json
# Import the sys module for exiting the program on errors
import sys
# Import the time module for sleeping between API requests
import time
# Import the datetime module for converting Unix timestamps to human-readable dates
from datetime import datetime, timezone
# Import the pathlib module for cross-platform file path handling
from pathlib import Path

# Import the requests library for making HTTP requests to Reddit's public JSON API
import requests
# Import the pandas library for creating and manipulating the output dataframe
import pandas as pd


# Define a constant user-agent header to identify our requests to Reddit
USER_AGENT = "keyword-scraper/1.0 (educational research tool)"

# Define the flat list of negative signal keywords to match against review text
KEYWORDS = [
    # --- Existential / Death Spiral ---
    "sinking ship",
    "get out while you can",
    "run away",
    "run don't walk",
    "avoid at all costs",
    "company is dying",
    "no future here",
    "about to implode",
    "house of cards",
    "rats leaving",
    "titanic",
    "dumpster fire",
    "circling the drain",
    "worst company",
    "dead end",
    "going under",
    "writing is on the wall",
    "beginning of the end",
    "this place is doomed",
    # --- Fraud / Dishonesty ---
    "fraud",
    "scam",
    "cooking the books",
    "faking numbers",
    "faking metrics",
    "padding numbers",
    "fake revenue",
    "channel stuffing",
    "misleading investors",
    "SEC",
    "lawsuit waiting to happen",
    "unethical",
    "illegal",
    "lying to customers",
    "bait and switch",
    "predatory",
    "deceptive",
    "falsifying",
    "cover up",
    "swept under the rug",
    "cooking metrics",
    "inflating numbers",
    # --- Revenue Collapse ---
    "nobody hitting quota",
    "can't hit quota",
    "quota is a joke",
    "quotas impossible to reach",
    "quotas are unrealistic",
    "nobody hits quota",
    "quota is unattainable",
    "set up to fail",
    "pipeline is dead",
    "pipeline dried up",
    "customers cancelling",
    "customers leaving in droves",
    "losing every deal",
    "revenue is down",
    "sales are tanking",
    "can't close anything",
    "deals falling through",
    "no inbound",
    "leads are garbage",
    "territory is dead",
    "book of business shrinking",
    "renewals tanking",
    "churn is out of control",
    "net negative retention",
    # --- Imminent Implosion ---
    "mass layoffs",
    "mass exodus",
    "everyone is leaving",
    "entire team quit",
    "half the team gone",
    "hiring freeze",
    "no backfill",
    "skeleton crew",
    "revolving door",
    "turnover is insane",
    "nobody stays longer than a year",
    "third round of layoffs",
    "another round of cuts",
    "reorg after reorg",
    "constant restructuring",
    # --- Leadership Failure ---
    "CEO is delusional",
    "leadership has no idea",
    "leadership is clueless",
    "management is incompetent",
    "executives don't care",
    "out of touch leadership",
    "zero transparency",
    "leadership in denial",
    "yes men everywhere",
    "toxic leadership",
    "narcissist CEO",
    "drinking the kool aid",
    "emperor has no clothes",
    # --- Product Failure ---
    "product is garbage",
    "product doesn't work",
    "product is broken",
    "clients hate the product",
    "customers complain constantly",
    "worst product in the market",
    "product is a joke",
    "falling behind competitors",
    "lost its edge",
    "product hasn't improved",
    "technical debt",
    "held together with duct tape",
    "embarrassing product",
    # --- Compensation Deterioration ---
    "slashed commission",
    "cut our commission",
    "changed the comp plan",
    "comp plan is a joke",
    "pay cut",
    "clawbacks",
    "reduced benefits",
    "took away equity",
    "stock is worthless",
    "RSUs underwater",
    "OTE is a lie",
    "nobody makes OTE",
    "bait and switch comp",
    # --- Desperation Tactics ---
    "selling vaporware",
    "promising features that don't exist",
    "overselling",
    "overpromising",
    "smoke and mirrors",
    "all marketing no substance",
    "lipstick on a pig",
    "rearranging deck chairs",
    "robbing Peter to pay Paul",
    "burning through cash",
    "runway is short",
]


def resolve_ticker(ticker: str, config: dict) -> dict:
    """Resolve a ticker to its config, looking it up dynamically if not pre-configured."""
    # Get the tickers dictionary from the config
    tickers = config.get("tickers", {})
    # Check if the ticker already exists in the config
    if ticker in tickers:
        # Return the pre-configured mapping for this ticker
        return tickers[ticker]
    # The ticker is not in the config, so we need to look it up dynamically
    print(f"  Ticker {ticker} not in config.json, attempting dynamic lookup...")
    # Try to find the company name by querying Yahoo Finance
    try:
        # Import the urllib module for making HTTP requests to a ticker lookup API
        import urllib.request
        # Import the urllib error module for handling HTTP errors
        import urllib.error
        # Build the Yahoo Finance quote URL for ticker info lookup
        url = f"https://query1.finance.yahoo.com/v7/finance/quote?symbols={ticker}"
        # Create a request object with a browser-like user agent to avoid blocks
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        # Send the HTTP request and read the response
        with urllib.request.urlopen(req, timeout=10) as resp:
            # Parse the JSON response body
            data = json.loads(resp.read().decode())
        # Extract the list of quote results from the response
        results = data.get("quoteResponse", {}).get("result", [])
        # Check if any results were returned
        if results:
            # Get the short company name from the first result
            short_name = results[0].get("shortName", "")
            # Get the long company name from the first result as a fallback
            long_name = results[0].get("longName", short_name)
            # Use the shorter of the two names as the company name
            company_name = short_name if short_name else long_name
        # If no results were returned from the API
        else:
            # Fall back to using the ticker symbol itself as the company name
            company_name = ticker
    # Catch any errors during the HTTP lookup
    except Exception as e:
        # Print a warning that the lookup failed
        print(f"  WARNING: Could not look up ticker {ticker}: {e}")
        # Fall back to using the ticker symbol itself as the company name
        company_name = ticker
    # Strip common suffixes like "Inc.", "Corp.", "Ltd." from the company name for cleaner search terms
    clean_name = company_name
    # Define a list of common corporate suffixes to remove
    suffixes = [", Inc.", ", Inc", " Inc.", " Inc", " Corporation", " Corp.", " Corp",
                " Ltd.", " Ltd", " Co.", " Co", " PLC", " plc", " SE", " NV", " AG",
                " Holdings", " Group", " Brands"]
    # Iterate over each suffix to check and remove
    for suffix in suffixes:
        # Check if the company name ends with this suffix
        if clean_name.endswith(suffix):
            # Remove the suffix from the end of the company name
            clean_name = clean_name[: -len(suffix)]
            # Stop checking after the first match
            break
    # Build the search terms list: the cleaned company name plus the raw ticker symbol
    search_terms = [clean_name]
    # Only add the ticker as a separate search term if it differs from the clean name
    if ticker.upper() != clean_name.upper():
        # Append the ticker symbol to the search terms list
        search_terms.append(ticker)
    # Get the default subreddit list from config, falling back to general finance subs
    default_subs = config.get("default_subreddits", [
        "stocks", "wallstreetbets", "investing", "business", "technology"
    ])
    # Build the ticker config dictionary with the dynamically resolved values
    ticker_config = {
        # Store the original company name from the lookup
        "company_name": company_name,
        # Store the computed search terms
        "search_terms": search_terms,
        # Use the default subreddit list for unknown tickers
        "subreddits": default_subs,
    }
    # Print the resolved company info so the user can verify
    print(f"  Resolved: {company_name}")
    # Print which search terms will be used
    print(f"  Search terms: {search_terms}")
    # Print which subreddits will be searched
    print(f"  Subreddits: {default_subs}")
    # Return the dynamically built ticker config
    return ticker_config


def load_config(config_path: str) -> dict:
    """Load and validate the configuration file."""
    # Build the full path to the config file
    path = Path(config_path)
    # Check whether the config file exists on disk
    if not path.exists():
        # Print an error message if the config file is missing
        print(f"Error: Config file '{config_path}' not found.")
        # Exit the program with a non-zero status code
        sys.exit(1)
    # Open the config file for reading
    with open(path, "r", encoding="utf-8") as f:
        # Parse the JSON content into a Python dictionary
        config = json.load(f)
    # Return the parsed configuration dictionary
    return config


def reddit_get(url: str, params: dict) -> dict:
    """Make a GET request to Reddit's JSON API with automatic retry on 429 rate limits."""
    # Set the request headers with our user agent
    headers = {"User-Agent": USER_AGENT}
    # Try up to 4 times with increasing backoff delays
    for attempt in range(4):
        # Make the HTTP GET request to Reddit's JSON API
        response = requests.get(url, params=params, headers=headers, timeout=15)
        # Check if we got a 429 Too Many Requests response
        if response.status_code == 429:
            # Calculate the wait time: 5, 10, 20, 40 seconds with exponential backoff
            wait = 5 * (2 ** attempt)
            # Print a message showing we're waiting before retrying
            print(f"[rate limited, waiting {wait}s]", end=" ", flush=True)
            # Sleep for the calculated wait time
            time.sleep(wait)
            # Continue to the next retry attempt
            continue
        # Raise an exception if the HTTP response indicates a non-429 error
        response.raise_for_status()
        # Parse the JSON response body and return it
        return response.json()
    # If all retries were exhausted, raise the last response as an error
    response.raise_for_status()
    # This line is unreachable but satisfies type checkers
    return {}


def reddit_search(sub_name: str, query: str, after: str = None) -> list[dict]:
    """Search a subreddit using Reddit's public JSON API and return post data."""
    # Build the Reddit search URL using old.reddit.com for more lenient rate limits
    url = f"https://old.reddit.com/r/{sub_name}/search.json"
    # Define the query parameters for the search request
    params = {
        # Pass the search query string
        "q": query,
        # Sort results by newest first
        "sort": "new",
        # Only return results from the past year
        "t": "year",
        # Limit to 100 results per request (Reddit JSON API max)
        "limit": 100,
        # Restrict search to this subreddit only
        "restrict_sr": "on",
        # Request the raw JSON format
        "raw_json": 1,
    }
    # If a pagination token was provided, add it to the parameters
    if after:
        # Set the 'after' parameter for fetching the next page of results
        params["after"] = after
    # Use the shared reddit_get function with retry logic
    return reddit_get(url, params)


def fetch_comments(permalink: str) -> list[dict]:
    """Fetch all comments for a post using Reddit's public JSON API."""
    # Build the full URL to the post's comment JSON endpoint using old.reddit.com
    url = f"https://old.reddit.com{permalink}.json"
    # Define the query parameters for the comment request
    params = {
        # Request the raw JSON format to avoid HTML encoding
        "raw_json": 1,
        # Limit the comment depth to keep response size manageable
        "limit": 500,
    }
    # Use the shared reddit_get function with retry logic
    data = reddit_get(url, params)
    # Initialize an empty list to collect all extracted comments
    comments = []
    # Check that the response has at least two listings (post + comments)
    if len(data) >= 2:
        # Get the children array from the comments listing
        comment_children = data[1].get("data", {}).get("children", [])
        # Call the recursive function to flatten all comments from the tree
        _extract_comments(comment_children, comments)
    # Return the flat list of comment dictionaries
    return comments


def _extract_comments(children: list, result: list) -> None:
    """Recursively extract comments from Reddit's nested comment JSON structure."""
    # Iterate over each child element in the comments list
    for child in children:
        # Get the kind field to check if this is a comment (t1) or a "more" object
        kind = child.get("kind", "")
        # Only process actual comment objects, not "more" placeholders
        if kind == "t1":
            # Get the comment's data dictionary
            comment_data = child.get("data", {})
            # Append the comment data to the result list
            result.append(comment_data)
            # Check if this comment has nested replies
            replies = comment_data.get("replies", "")
            # Verify that replies is a dictionary (not an empty string)
            if isinstance(replies, dict):
                # Get the children array from the replies listing
                reply_children = replies.get("data", {}).get("children", [])
                # Recursively extract comments from the nested replies
                _extract_comments(reply_children, result)


def match_keywords(text: str) -> list[str]:
    """Return a list of all signal keywords found in the given text."""
    # Convert the text to lowercase for case-insensitive matching
    lower_text = text.lower()
    # Build a list of all keywords that appear as substrings in the lowercase text
    matched = [kw for kw in KEYWORDS if kw.lower() in lower_text]
    # Return the list of matched keywords
    return matched


def scrape_ticker(ticker: str, ticker_config: dict) -> list[dict]:
    """Scrape Reddit for a single ticker and return flagged records."""
    # Extract the company name from the ticker config
    company_name = ticker_config["company_name"]
    # Extract the list of search terms from the ticker config
    search_terms = ticker_config["search_terms"]
    # Extract the list of subreddit names from the ticker config
    subreddits = ticker_config["subreddits"]
    # Initialize an empty list to collect all flagged records for this ticker
    records = []
    # Track IDs we've already processed to avoid duplicate entries
    seen_ids = set()

    # Print a header showing which ticker and company is being scraped
    print(f"\n--- Scanning {ticker} ({company_name}) ---")

    # Iterate over each subreddit in the ticker's subreddit list
    for sub_name in subreddits:
        # Iterate over each search term for the current ticker
        for query in search_terms:
            # Print progress showing the current subreddit and search query
            print(f"  Searching r/{sub_name} for '{query}'...", end=" ", flush=True)

            # Initialize a counter for posts found in this search
            post_count = 0
            # Initialize a counter for flagged items in this search
            flagged_count = 0
            # Initialize the pagination token to None for the first page
            after_token = None
            # Set the maximum number of pages to fetch (5 pages * 100 = 500 posts max)
            max_pages = 5

            # Loop through up to max_pages pages of search results
            for page in range(max_pages):
                # Attempt to perform the Reddit search; handle errors gracefully
                try:
                    # Execute the search on the subreddit via the JSON API
                    search_data = reddit_search(sub_name, query, after=after_token)
                # Catch HTTP errors like 404 (subreddit not found) or 403 (private)
                except requests.exceptions.HTTPError as e:
                    # Check if this is a 404 or 403 error indicating the subreddit doesn't exist
                    if e.response is not None and e.response.status_code in (403, 404):
                        # Print a warning that the subreddit could not be accessed
                        print(f"WARNING: r/{sub_name} not accessible (HTTP {e.response.status_code})")
                    # Handle other HTTP errors
                    else:
                        # Print a warning about the failed search
                        print(f"WARNING: Search failed: {e}")
                    # Break out of the pagination loop for this search
                    break
                # Catch any other exceptions during the search
                except Exception as e:
                    # Print a warning about the unexpected error
                    print(f"WARNING: Search failed: {e}")
                    # Break out of the pagination loop for this search
                    break

                # Extract the listing data from the search response
                listing_data = search_data.get("data", {})
                # Get the list of post children from the listing
                children = listing_data.get("children", [])
                # Get the 'after' token for the next page of results
                after_token = listing_data.get("after")

                # Check if this page returned no results
                if not children:
                    # Break out of the pagination loop since there are no more results
                    break

                # Iterate over each post returned in this page of search results
                for child in children:
                    # Get the post's data dictionary
                    post_data = child.get("data", {})
                    # Get the post's unique ID
                    post_id = post_data.get("id", "")
                    # Increment the post counter
                    post_count += 1

                    # Build a unique identifier for this post's body text
                    post_body_id = f"post_{post_id}"
                    # Check if we haven't already processed this post's body
                    if post_body_id not in seen_ids:
                        # Add the post body ID to the seen set to prevent duplicates
                        seen_ids.add(post_body_id)
                        # Get the post's selftext body content, defaulting to empty string
                        post_text = post_data.get("selftext", "") or ""
                        # Get the post's title
                        post_title = post_data.get("title", "")
                        # Combine the post title and body for keyword matching
                        full_post_text = f"{post_title} {post_text}"
                        # Check the combined text against all signal keywords
                        post_matches = match_keywords(full_post_text)
                        # If at least one keyword was matched in the post
                        if post_matches:
                            # Increment the flagged items counter
                            flagged_count += 1
                            # Convert the post's UTC timestamp to a human-readable date string
                            post_date = datetime.fromtimestamp(
                                post_data.get("created_utc", 0), tz=timezone.utc
                            ).strftime("%Y-%m-%d %H:%M:%S")
                            # Determine the text snippet: use selftext if available, otherwise use the title
                            snippet_source = post_text if post_text else post_title
                            # Truncate the snippet to the first 300 characters
                            snippet = snippet_source[:300]
                            # Get the post's permalink for building the full URL
                            permalink = post_data.get("permalink", "")
                            # Append a dictionary representing this flagged post to the records list
                            records.append(
                                {
                                    # Store the stock ticker symbol
                                    "ticker": ticker,
                                    # Store the human-readable date
                                    "date": post_date,
                                    # Store the subreddit name
                                    "subreddit": sub_name,
                                    # Store the matched keywords as a comma-separated string
                                    "matched_keywords": ", ".join(post_matches),
                                    # Store the post title
                                    "post_title": post_title,
                                    # Store the truncated text snippet
                                    "text_snippet": snippet,
                                    # Store the post's score (upvotes minus downvotes)
                                    "score": post_data.get("score", 0),
                                    # Build and store the full URL to the post
                                    "url": f"https://reddit.com{permalink}",
                                }
                            )

                    # Get the post's permalink for fetching comments
                    post_permalink = post_data.get("permalink", "")
                    # Only fetch comments if the post has a valid permalink
                    if post_permalink:
                        # Attempt to fetch and process comments for this post
                        try:
                            # Fetch all comments for this post via the JSON API
                            comments = fetch_comments(post_permalink)
                            # Iterate over each comment dictionary
                            for comment_data in comments:
                                # Get the comment's unique ID
                                cid = comment_data.get("id", "")
                                # Build a unique identifier for this comment
                                comment_uid = f"comment_{cid}"
                                # Check if we haven't already processed this comment
                                if comment_uid not in seen_ids:
                                    # Add the comment ID to the seen set to prevent duplicates
                                    seen_ids.add(comment_uid)
                                    # Get the comment's body text, defaulting to empty string
                                    comment_text = comment_data.get("body", "") or ""
                                    # Check the comment text against all signal keywords
                                    comment_matches = match_keywords(comment_text)
                                    # If at least one keyword was matched in the comment
                                    if comment_matches:
                                        # Increment the flagged items counter
                                        flagged_count += 1
                                        # Convert the comment's UTC timestamp to a human-readable date string
                                        comment_date = datetime.fromtimestamp(
                                            comment_data.get("created_utc", 0), tz=timezone.utc
                                        ).strftime("%Y-%m-%d %H:%M:%S")
                                        # Truncate the comment body to the first 300 characters
                                        snippet = comment_text[:300]
                                        # Get the comment's permalink for building the full URL
                                        comment_permalink = comment_data.get("permalink", "")
                                        # Append a dictionary representing this flagged comment to the records list
                                        records.append(
                                            {
                                                # Store the stock ticker symbol
                                                "ticker": ticker,
                                                # Store the human-readable date
                                                "date": comment_date,
                                                # Store the subreddit name
                                                "subreddit": sub_name,
                                                # Store the matched keywords as a comma-separated string
                                                "matched_keywords": ", ".join(comment_matches),
                                                # Store the parent post's title for context
                                                "post_title": post_data.get("title", ""),
                                                # Store the truncated comment text snippet
                                                "text_snippet": snippet,
                                                # Store the comment's score (upvotes minus downvotes)
                                                "score": comment_data.get("score", 0),
                                                # Build and store the full URL to the comment
                                                "url": f"https://reddit.com{comment_permalink}",
                                            }
                                        )
                        # Catch any exceptions during comment fetching
                        except Exception:
                            # Silently skip comments that fail to load and continue
                            pass

                        # Sleep between comment fetches to respect rate limits
                        time.sleep(1)

                # If there is no next page token, stop paginating
                if not after_token:
                    # Break out of the pagination loop
                    break

                # Sleep for 1 second between search pages to respect rate limits
                time.sleep(1)

            # Print the count of posts found and items flagged for this search
            print(f"{post_count} posts found, {flagged_count} flagged")

            # Sleep for 1 second between different search queries to respect rate limits
            time.sleep(1)

    # Print a summary of total flagged records for this ticker
    print(f"  Total flagged records for {ticker}: {len(records)}")
    # Return the list of all flagged records for this ticker
    return records


def write_output(records: list[dict], output_path: str) -> None:
    """Write the flagged records to an Excel file."""
    # Check if there are no records to write
    if not records:
        # Print a message indicating no results were found
        print("\nNo flagged records found. No output file created.")
        # Return early since there's nothing to write
        return

    # Create a pandas DataFrame from the list of record dictionaries
    df = pd.DataFrame(records)
    # Sort the DataFrame first by ticker ascending, then by date descending
    df = df.sort_values(by=["ticker", "date"], ascending=[True, False])
    # Reset the DataFrame index after sorting so it starts from 0
    df = df.reset_index(drop=True)
    # Write the DataFrame to an Excel file using the openpyxl engine
    df.to_excel(output_path, index=False, engine="openpyxl")
    # Print a success message with the file path and total row count
    print(f"\nOutput written to {output_path} ({len(df)} rows)")


def main() -> None:
    """Main entry point: parse arguments, run scraper, and produce output."""
    # Create an argument parser with a description of the tool
    parser = argparse.ArgumentParser(
        # Set the description shown in the help text
        description="Reddit keyword scraper for stock ticker sentiment signals"
    )
    # Add the --ticker argument for scanning one or more tickers (comma-separated)
    parser.add_argument(
        # Define the flag name
        "--ticker",
        # Store the value as a string
        type=str,
        # Set the help text for this argument
        help="Scan one or more tickers, comma-separated (e.g., CRM or CRM,AAPL,MSFT)",
    )
    # Add the --all flag for scanning every ticker in the config
    parser.add_argument(
        # Define the flag name
        "--all",
        # Store True when this flag is present
        action="store_true",
        # Set the help text for this argument
        help="Scan all tickers in config.json",
    )
    # Add the --config argument to allow specifying a custom config file path
    parser.add_argument(
        # Define the flag name
        "--config",
        # Store the value as a string
        type=str,
        # Set the default config file path
        default="config.json",
        # Set the help text for this argument
        help="Path to config file (default: config.json)",
    )
    # Add the --output argument to allow specifying a custom output file path
    parser.add_argument(
        # Define the flag name
        "--output",
        # Store the value as a string
        type=str,
        # Set the default output file path
        default="reddit_keyword_scan.xlsx",
        # Set the help text for this argument
        help="Output Excel file path (default: reddit_keyword_scan.xlsx)",
    )
    # Parse the command-line arguments into a namespace object
    args = parser.parse_args()

    # Check that the user specified either --ticker or --all
    if not args.ticker and not args.all:
        # Print an error message if neither argument was provided
        print("Error: Specify --ticker TICKER or --all")
        # Print the parser's help text to show valid usage
        parser.print_help()
        # Exit the program with a non-zero status code
        sys.exit(1)

    # Load the configuration from the specified config file
    config = load_config(args.config)

    # Get the tickers dictionary from the config
    tickers = config.get("tickers", {})

    # Determine which tickers to scan based on the command-line arguments
    if args.all:
        # If --all was specified, scan every ticker in the config
        tickers_to_scan = list(tickers.keys())
    else:
        # Split the ticker argument on commas to support multiple tickers
        tickers_to_scan = [t.strip().upper() for t in args.ticker.split(",")]

    # Print a header showing how many tickers will be scanned
    print(f"Starting scan for {len(tickers_to_scan)} ticker(s): {', '.join(tickers_to_scan)}")
    # Initialize an empty list to collect all flagged records across all tickers
    all_records = []

    # Iterate over each ticker that needs to be scanned
    for ticker in tickers_to_scan:
        # Resolve the ticker to its config, looking it up dynamically if not in config.json
        ticker_config = resolve_ticker(ticker, config)
        # Scrape Reddit for this ticker and collect flagged records
        records = scrape_ticker(ticker, ticker_config)
        # Extend the master list with the records found for this ticker
        all_records.extend(records)

    # Write all collected records to the output Excel file
    write_output(all_records, args.output)
    # Print a completion message
    print("Done.")


# Check if this script is being run directly (not imported as a module)
if __name__ == "__main__":
    # Call the main function to start the program
    main()
