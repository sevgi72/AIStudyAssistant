"""A short built-in lecture, so the app can be tried without a PDF."""

SAMPLE_NAME = "Sample - Data Structures.pdf"

SAMPLE_PAGES = [
    "Data Structures: Stacks, Queues and Searching\nLecture 1",
    "Stack\nA stack is a linear data structure that follows LIFO: Last In, First Out.\n"
    "Main operations: push adds an element to the top, pop removes the top element, "
    "peek reads the top element without removing it.\nEach operation takes O(1) time.",
    "Where stacks are used\nUndo in text editors.\nThe browser back button.\n"
    "The function call stack of a program.\nChecking that brackets are balanced.",
    "Queue\nA queue follows FIFO: First In, First Out.\n"
    "enqueue adds an element at the rear. dequeue removes an element from the front.\n"
    "With a linked list or a circular array both operations take O(1) time.",
    "Where queues are used\nPrinter task scheduling.\nCPU process scheduling.\n"
    "Breadth-first search (BFS) in graphs.",
    "Linear search\nCheck the elements one by one until the target is found.\n"
    "Works on unsorted data. Worst case time is O(n).",
    "Binary search\nWorks only on a sorted array.\n"
    "Compare the target with the middle element and throw away half of the array.\n"
    "Worst case time is O(log n).\nExample: for 1024 elements at most 11 comparisons are needed.",
    "Summary\nStack = LIFO. Queue = FIFO.\n"
    "Linear search is O(n). Binary search is O(log n) but needs sorted data.",
]
