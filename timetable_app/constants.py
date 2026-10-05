DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]

TIMESLOTS = ["8:30-9:30", "9:30-10:30", "10:45-11:45", "11:45-12:45",
             "1:30-2:30", "2:30-3:30", "3:30-4:30", "4:30-5:30"]

SLOTS_PER_DAY = len(TIMESLOTS)

# Labs take 2 back-to-back hours. They may only start at these slot indexes
# (0-based) so a lab never runs across the tea break or the lunch break.
LAB_LENGTH = 2
LAB_START_SLOTS = [0, 2, 4, 6]
