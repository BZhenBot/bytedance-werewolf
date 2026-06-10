#!/usr/bin/env python3
import sys
import os
import argparse

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.evaluation.reviewer import GameReviewer


def main():
    parser = argparse.ArgumentParser(description="Generate game review report")
    
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--game-id", type=str, help="Game ID to generate review for")
    group.add_argument("--latest", action="store_true", help="Use the latest game")
    
    parser.add_argument("--use-llm", action="store_true", default=False, help="Use LLM for narrative generation")
    parser.add_argument("--logs-dir", type=str, default="logs", help="Directory containing game logs")
    parser.add_argument("--reports-dir", type=str, default="reports", help="Directory to save reports")
    
    args = parser.parse_args()
    
    reviewer = GameReviewer(logs_dir=args.logs_dir, reports_dir=args.reports_dir)
    
    # Determine game ID
    if args.latest:
        game_id = reviewer.find_latest_game()
        if not game_id:
            print("Error: No game logs found")
            return 1
        print(f"Using latest game: {game_id}")
    else:
        game_id = args.game_id
    
    print(f"Generating review for game {game_id}...")
    
    review = reviewer.generate_review(game_id, use_llm=args.use_llm)
    
    if "error" in review:
        print(f"Error: {review['error']}")
        return 1
    
    # Save reports
    json_path = reviewer.save_review(review)
    print(f"JSON report saved to: {json_path}")
    
    md_path = reviewer.save_markdown_report(review)
    print(f"Markdown report saved to: {md_path}")
    
    print(f"\nGame ID: {review['game_id']}")
    print(f"Generated at: {review['generated_at']}")
    print(f"Winner: {review['game_summary'].get('winner', 'unknown')}")
    print(f"Total days: {review['game_summary'].get('total_days', 0)}")
    print(f"Key events: {len(review['key_events'])}")
    print(f"Turning points: {len(review['turning_points'])}")
    
    print("\nImprovement suggestions:")
    for i, suggestion in enumerate(review['improvement_suggestions'], 1):
        print(f"  {i}. {suggestion}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())
