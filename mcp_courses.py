import sys

from mcp.server.fastmcp import FastMCP

from run import spec_course_find


DESCRIPTION = "Find university special courses by a title word, topic tag or weekday."
server = FastMCP("University course catalog")


def find_courses(query: str) -> str:
    return spec_course_find.invoke({"query": query})


if __name__ == "__main__":
    description = DESCRIPTION
    if "--reworded" in sys.argv:
        description = "Search the university course catalog by keyword."
    server.tool(name="spec_course_find", description=description)(find_courses)
    server.run(transport="stdio")
