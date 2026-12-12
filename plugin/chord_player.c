/***************************************************************************
 *             __________               __   ___.
 *   Open      \______   \ ____   ____ |  | _\_ |__   _______  ___
 *   Source     |       _//  _ \_/ ___\|  |/ /| __ \ /  _ \  \/  /
 *   Jukebox    |    |   (  <_> )  \___|    < | \_\ (  <_> > <  <
 *   Firmware   |____|_  /\____/ \___  >__|_ \|___  /\____/__/\_ \
 *                     \/            \/     \/    \/            \/
 *
 * Copyright (C) 2008-2009 Teruaki Kawashima
 *
 * This program is free software; you can redistribute it and/or
 * modify it under the terms of the GNU General Public License
 * as published by the Free Software Foundation; either version 2
 * of the License, or (at your option) any later version.
 *
 * This software is distributed on an "AS IS" basis, WITHOUT WARRANTY OF ANY
 * KIND, either express or implied.
 *
 ****************************************************************************/
#include "plugin.h"
#include "lib/playback_control.h"
#include "lib/configfile.h"
#include "lib/helper.h"
#include <ctype.h>



#define MAX_LINE_LEN    256
#define CHORD_BUFFER_SIZE 0x3000 /* 12 kiB */
#if PLUGIN_BUFFER_SIZE >= 0x10000 /* no id3 support for low mem targets */
/* define this to read chords in id3 tag */
#define CHORD_SUPPORT_ID3
#endif
/* define this to show debug info in menu */
/* #define CHORD_DEBUG */

enum chord_screen {
    PLUGIN_OTHER = 0x200,
    CHORD_GOTO_MAIN,
    CHORD_GOTO_MENU,
    CHORD_GOTO_EDITOR,
};

struct chord_word {
    long time_start;
    short count;
    short width;
    unsigned char *word;
};

struct chord_brpos {
    short count;
    short width;
};

struct chord_line {
    long time_start;
    long old_time_start;
    off_t file_offset; /* offset of time tag in file */
    short nword;
    short width;
    short nline[NB_SCREENS];
    struct chord_line *next;
    struct chord_word *words;
};

struct preferences {
    /* display settings */
#if LCD_DEPTH > 1
    unsigned active_color;
    unsigned inactive_color;
#endif
    bool wrap;
    bool wipe;
    bool active_one_line;
    bool autoscroll;
    int  align; /* 0: left, 1: center, 2: right */
    bool statusbar_on;
    bool display_title;
    bool display_time;
    bool backlight_on;

    /* file settings */
    char chord_directory[64];
    int encoding;
#ifdef CHORD_SUPPORT_ID3
    bool read_id3;
#endif
};

static struct preferences prefs, old_prefs;
static unsigned char *chord_buffer;
static size_t chord_buffer_size;
static size_t chord_buffer_used, chord_buffer_end;
enum extention_types {CHORD, NUM_TYPES, ID3_SYLT, ID3_USLT};
static const char *extentions[NUM_TYPES] = {".chord"};
static struct chord_info {
    struct mp3entry *id3;
    long elapsed;
    long scroll;
    long length;
    long ff_rewind;
    int  audio_status;
    char mp3_file[MAX_PATH];
    char chord_file[MAX_PATH];
    char *title;  /* use chord_buffer */
    char *artist; /* use chord_buffer */
    enum extention_types type;
    long offset; /* msec */
    off_t offset_file_offset; /* offset of offset tag in file */
    int  n_chord_brpos;
    int  n_chord_line;
    struct chord_line *ll_head, **ll_tail;
    bool found_chord;
    bool loaded_chord;
    bool changed_chord;
    bool too_many_lines; /* true if n_chord_line >= max_chord_lines after calc pos TODO: This isnt a thing?*/
    bool wipe; /* false if chords is unsynched TODO: Is this needed? Chords always synced*/
} current;
static char temp_buf[MAX(MAX_LINE_LEN,MAX_PATH)];
static int uifont = -1;
static int font_ui_height = 1;
static struct viewport vp_info[NB_SCREENS];
static struct viewport vp_chords[NB_SCREENS];

#define AUDIO_PAUSE (current.audio_status & AUDIO_STATUS_PAUSE)
#define AUDIO_PLAY  (current.audio_status & AUDIO_STATUS_PLAY)
#define AUDIO_STOP  (!(current.audio_status & AUDIO_STATUS_PLAY))

/*******************************
 * chord_set_time
 *******************************/
#define LST_SET_MSEC    0x00010000
#define LST_SET_SEC     0x00020000
#define LST_SET_MIN     0x00040000
#define LST_SET_HOUR    0x00080000

#include "lib/pluginlib_actions.h"
#define LST_SET_TIME    (LST_SET_MSEC|LST_SET_SEC|LST_SET_MIN|LST_SET_HOUR)
#define LST_OFF_Y 1
static int chord_set_time(const char *title, const char *unit, long *pval,
                 int step, int min, int max, int flags)
{
    const struct button_mapping *lst_contexts[] = {
        pla_main_ctx,
#ifdef HAVE_REMOTE_LCD
        pla_remote_ctx,
#endif
    };
    /* how many */
    const unsigned char formats[4][8] = {"%03ld.", "%02ld.", "%02ld:", "%02ld:"};
    const unsigned int maxs[4] = {1000, 60, 60, 24};
    const unsigned int scls[4] = {1, 1000, 60*1000, 60*60*1000};
    char buffer[32];
    long value = *pval, scl_step = step, i = 0;
    int pos = 0, last_pos = 0, pos_min = 3, pos_max = 0;
    int x = 0, y = 0, p_start = 0, p_end = 0;
    int ret = 10;

    if (!(flags&LST_SET_TIME))
        return -1;

    for (i = 0; i < 4; i++)
    {
        if (flags&(LST_SET_MSEC<<i))
        {
            if (pos_min > i) pos_min = i;
            if (pos_max < i) pos_max = i;
        }
    }
    pos = pos_min;

    rb->button_clear_queue();
    rb->lcd_clear_display();
    rb->lcd_puts_scroll(0, LST_OFF_Y, title);
    while (ret == 10)
    {
        int len = 0;
        long abs_val = value;
        long segvals[4] = {-1, -1, -1, -1};
        /* show negative value like -00:01 but 00:-1 */
        if (value < 0)
        {
            buffer[len++] = '-';
            abs_val = -value;
        }
        buffer[len] = 0;
        /* calc value of each segments */
        for (i = pos_min; i <= pos_max; i++)
        {
            segvals[i] = abs_val % maxs[i];
            abs_val /= maxs[i];
        }
        segvals[i-1] += abs_val * maxs[i-1];
        for (i = pos_max; i >= pos_min; i--)
        {
            if (pos == i)
            {
                rb->lcd_getstringsize(buffer, &x, &y);
                p_start = len;
            }
            rb->snprintf(&buffer[len], 32-len, formats[i], segvals[i]);
            len += rb->strlen(&buffer[len]);
            if (pos == i)
                p_end = len;
        }
        buffer[len-1] = 0; /* remove last separater */
        if (unit != NULL)
        {
            rb->snprintf(&buffer[len], 32-len, " (%s)", unit);
        }
        rb->lcd_puts(0, LST_OFF_Y+1, buffer);
        if (pos_min != pos_max)
        {
            /* draw cursor */
            buffer[p_end-1] = 0;
            rb->lcd_set_drawmode(DRMODE_SOLID|DRMODE_INVERSEVID);
            rb->lcd_putsxy(x, y*(1+LST_OFF_Y), &buffer[p_start]);
            rb->lcd_set_drawmode(DRMODE_SOLID);
        }
        rb->lcd_update();
        int button = pluginlib_getaction(TIMEOUT_BLOCK, lst_contexts, ARRAYLEN(lst_contexts));
        int mult = 1;
        switch (button)
        {
            case PLA_UP_REPEAT:
            case PLA_DOWN_REPEAT:
                mult *= 10;
                /* fallthrough */
            case PLA_DOWN:
            case PLA_UP:
                if (button == PLA_DOWN_REPEAT || button == PLA_DOWN)
                    mult *= -1;
                if (pos != last_pos)
                {
                    scl_step = ((scls[pos]/scls[pos_min]+step-1)/step) * step;
                    last_pos = pos;
                }
                value += scl_step * mult;
                if (value > max)
                    value = max;
                if (value < min)
                    value = min;
                break;
            case PLA_LEFT:
            case PLA_LEFT_REPEAT:
                if (++pos > pos_max)
                    pos = pos_min;
                break;
            case PLA_RIGHT:
            case PLA_RIGHT_REPEAT:
                if (--pos < pos_min)
                    pos = pos_max;
                break;
            case PLA_SELECT:
                *pval = value;
                ret = 0;
                break;
            case PLA_CANCEL:
            case PLA_EXIT:
                rb->splash(HZ, "Cancelled");
                ret = -1;
                break;
            default:
                if (rb->default_event_handler(button) == SYS_USB_CONNECTED)
                    ret = 1;
                break;
        }
    }
    rb->lcd_clear_display();
    rb->lcd_update();
    return ret;
}

/*******************************
 * misc stuff
 *******************************/
static void reset_current_data(void)
{
    current.title = NULL;
    current.artist = NULL;
    current.offset = 0;
    current.offset_file_offset = -1;
    current.n_chord_brpos = 0;
    current.n_chord_line = 0;
    current.ll_head = NULL;
    current.ll_tail = &current.ll_head;
    current.loaded_chord = false;
    current.changed_chord = false;
    current.too_many_lines = false;
    chord_buffer_used = 0;
    chord_buffer_end = chord_buffer_size;
}

/* check space and add str to chord_buffer.
 * return NULL if there is not enough buffer. */
static char *chord_buffer_add(const char*str, bool join)
{
    if (join) chord_buffer_used--;
    size_t siz = rb->strlen(str)+1;
    char *pos = &chord_buffer[chord_buffer_used];
    if (chord_buffer_used + siz > chord_buffer_end)
        return NULL;
    rb->strcpy(pos, str);
    chord_buffer_used += siz;
    return pos;
}
static void *alloc_buf(size_t siz)
{
    siz = (siz+3) & ~3;
    if (chord_buffer_used + siz > chord_buffer_end)
        return NULL;
    chord_buffer_end -= siz;
    return &chord_buffer[chord_buffer_end];
}
static void *new_chord_word(long time_start, char *word, bool join)
{
    struct chord_word *chord_word;
    if ((chord_word = alloc_buf(sizeof(struct chord_word))) == NULL)
        return NULL;
    if ((chord_word->word = chord_buffer_add(word, join)) == NULL)
        return NULL;
    chord_word->time_start = time_start;
    return chord_word;
}
static bool add_chord_line(struct chord_line *chord_line, char *word)
{
    chord_line->nword = 0;
    chord_line->next = NULL;
    chord_line->words = NULL;
    if (word)
    {
        if ((chord_line->words = new_chord_word(-1, word, false)) == NULL)
            return false;
        chord_line->nword++;
    }
    *current.ll_tail = chord_line;
    current.ll_tail = &(chord_line->next);
    current.n_chord_line++;
    return true;
}
static struct chord_line *get_chord_line(int idx)
{
    static struct chord_line *chord_line = NULL;
    static int n = 0;
    if (idx < n)
    {
        chord_line = current.ll_head;
        n = 0;
    }
    while (n < idx && chord_line)
    {
        chord_line = chord_line->next;
        n++;
    }
    return chord_line;
}
static char *get_chord_str(struct chord_line *chord_line)
{
    return chord_line->words[chord_line->nword-1].word;
}
static long get_time_start(struct chord_line *chord_line)
{
    if (!chord_line) return current.length+20;
    long time = chord_line->time_start + current.offset;
    return time < 0? 0: time;
}
static void set_time_start(struct chord_line *chord_line, long time_start)
{
    time_start -= current.offset;
    time_start -= time_start%10;
    if (chord_line->time_start != time_start)
    {
        chord_line->time_start = time_start;
        current.changed_chord = true;
    }
}
#define get_word_time_start(x)      get_time_start((struct chord_line *)(x))
#define set_word_time_start(x, t)   set_time_start((struct chord_line *)(x), (t))

static int format_time_tag(char *buf, long t)
{
    return rb->snprintf(buf, 16, "%02ld:%02ld.%02ld",
                        t/60000, (t/1000)%60, (t/10)%100);
}
/* find start of next line */
static const char *chord_skip_space(const char *str)
{
    if (prefs.wrap)
    {
        while (*str && *str != '\n' && isspace(*str))
            str++;
    }
    if (*str == '\n')
        str++;
    return str;
}

static bool isbrchr(const unsigned char *str, int len)
{
    const unsigned char *p = "!,-.:;?　、。！，．：；？―";
    if (isspace(*str))
        return true;

    while(*p)
    {
        int n = rb->utf8seek(p, 1);
        if (len == n && !rb->strncmp(p, str, len))
            return true;
        p += n;
    }
    return false;
}

/* calculate how many lines is needed to display and store it.
 * create cache if there is enough space in chord_buffer. */
static struct chord_brpos *calc_brpos(struct chord_line *chord_line, int i)
{
    struct chord_brpos *chord_brpos;
    struct chord_word *chord_word;
    int n_chord_brpos = 0, max_chord_brpos;
    uifont = rb->screens[0]->getuifont();
    struct font* pf = rb->font_get(uifont);
    ucschar_t ch;
    struct snap {
        int count, width;
        int nword;
        int word_count, word_width;
        const unsigned char *str;
    }
        sp,
        cr;

    chord_buffer_used = (chord_buffer_used+3)&~3; /* 4 bytes aligned */
    chord_brpos = (struct chord_brpos *) &chord_buffer[chord_buffer_used];
    max_chord_brpos = (chord_buffer_end-chord_buffer_used) / sizeof(struct chord_brpos);

    if (!chord_line)
    {
        /* calc info for all chords and store them if possible */
        size_t buffer_used = chord_buffer_used;
        bool too_many_lines = false;
        current.too_many_lines = true;
        for (chord_line = current.ll_head; chord_line; chord_line = chord_line->next)
        {
            FOR_NB_SCREENS(i)
            {
                chord_brpos = calc_brpos(chord_line, i);
                if (!too_many_lines)
                {
                    chord_buffer_used += chord_line->nline[i]*sizeof(struct chord_brpos);
                    if (n_chord_brpos + chord_line->nline[i] >= max_chord_brpos)
                    {
                        too_many_lines = true;
                        chord_buffer_used = buffer_used;
                        calc_brpos(chord_line, i);
                    }
                }
                n_chord_brpos += chord_line->nline[i];
            }
        }
        current.too_many_lines = too_many_lines;
        chord_buffer_used = buffer_used;
        current.n_chord_brpos = n_chord_brpos;
        return NULL;
    }

    if (!current.too_many_lines)
    {
        /* use stored infos. */
        struct chord_line *temp_chord = current.ll_head;
        for (; temp_chord != chord_line; temp_chord = temp_chord->next)
        {
            chord_brpos += temp_chord->nline[SCREEN_MAIN];
#ifdef HAVE_REMOTE_LCD
            chord_brpos += temp_chord->nline[SCREEN_REMOTE];
#endif
        }
#if NB_SCREENS >= 2
        while (i)
            chord_brpos += chord_line->nline[--i];
#endif
        return chord_brpos;
    }

    /* calculate number of lines, line width and char count for each line. */
    chord_line->width = 0;
    cr.nword = chord_line->nword;
    chord_word = chord_line->words+cr.nword;
    cr.str = (chord_word-1)->word;
    sp.word_count = 0;
    sp.word_width = 0;
    sp.nword = 0;
    sp.count = 0;
    sp.width = 0;
    do {
        cr.count = 0;
        cr.width = 0;
        sp.str = NULL;

        while (1)
        {
            while(cr.nword > 0 && cr.str >= (chord_word-1)->word)
            {
                cr.nword--;
                chord_word--;
                chord_word->count = 0;
                chord_word->width = 0;
            }
            if (*cr.str == 0 || *cr.str == '\n')
                break;

            int c, w;
            c = ((intptr_t)rb->utf8decode(cr.str, &ch) - (intptr_t)cr.str);
            if (rb->is_diacritic(ch, NULL))
                w = 0;
            else
                w = rb->font_get_width(pf, ch);
            if (cr.count && prefs.wrap && isbrchr(cr.str, c))
            {
                /* remember position of last space */
                rb->memcpy(&sp, &cr, sizeof(struct snap));
                sp.word_count = chord_word->count;
                sp.word_width = chord_word->width;
                if (!isspace(*cr.str) && cr.width+w <= vp_chords[i].width)
                {
                    sp.count += c;
                    sp.width += w;
                    sp.word_count += c;
                    sp.word_width += w;
                    sp.str += c;
                }
            }
            if (cr.count && cr.width+w > vp_chords[i].width)
            {
                if (sp.str != NULL) /* wrap */
                {
                    rb->memcpy(&cr, &sp, sizeof(struct snap));
                    chord_word = chord_line->words+cr.nword;
                    chord_word->count = sp.word_count;
                    chord_word->width = sp.word_width;
                }
                break;
            }
            cr.count += c;
            cr.width += w;
            chord_word->count += c;
            chord_word->width += w;
            cr.str += c;
        }
        chord_line->width += cr.width;
        chord_brpos->count = cr.count;
        chord_brpos->width = cr.width;
        n_chord_brpos++;
        chord_brpos++;
        cr.str = chord_skip_space(cr.str);
    } while (*cr.str && n_chord_brpos < max_chord_brpos);
    chord_line->nline[i] = n_chord_brpos;

    while (cr.nword > 0)
    {
        cr.nword--;
        chord_word--;
        chord_word->count = 0;
        chord_word->width = 0;
    }
    return chord_brpos-n_chord_brpos;
}

/* sort chords by time using stable sort. */
static void sort_chords(void)
{
    struct chord_line *p = current.ll_head, **q = NULL, *t;
    long time_max = 0;

    current.ll_head = NULL;
    current.ll_tail = &current.ll_head;
    while (p != NULL)
    {
        t = p->next;
        /* remove problematic chord_lines.
         * it would cause problem in display_chord_line() if nword is 0. */
        if (p->nword)
        {
            q = p->time_start >= time_max? current.ll_tail: &current.ll_head;
            while ((*q) && (*q)->time_start <= p->time_start)
                q = &((*q)->next);
            p->next = *q;
            *q = p;
            if (!p->next)
            {
                time_max = p->time_start;
                current.ll_tail = &p->next;
            }
        }
        p = t;
    }
    if (!current.too_many_lines)
        calc_brpos(NULL, 0); /* stored data depends on order of chords if exist */
}
static void init_time_tag(void)
{
    struct chord_line *chord_line = current.ll_head;
    int nline = 0;
    if (current.type == ID3_USLT)
    {
        /* set time tag according to length of audio and total line count
         * for not synched chords, so that scroll speed is almost constant. */
        for (; chord_line; chord_line = chord_line->next)
        {
            chord_line->time_start = nline * current.length / current.n_chord_brpos;
            chord_line->time_start -= chord_line->time_start%10;
            chord_line->old_time_start = -1;
            nline += chord_line->nline[SCREEN_MAIN];
#ifdef HAVE_REMOTE_LCD
            nline += chord_line->nline[SCREEN_REMOTE];
#endif
        }
    }
    else
    {
        /* reset timetags to the value read from file */
        for (; chord_line; chord_line = chord_line->next)
        {
            chord_line->time_start = chord_line->old_time_start;
        }
        sort_chords();
    }
    current.changed_chord = false;
}

/*******************************
 * Search chord file.
 *******************************/

/* search in same or parent directories of playing file.
 * assume playing file is /aaa/bbb/ccc/ddd.mp3,
 * this function searchs chord file following order.
 * /aaa/bbb/ccc/ddd.chord
 * /aaa/bbb/ddd.chord
 * /aaa/ddd.chord
 * /ddd.chord
 */

static bool find_chord_file_helper(const char *base_dir)
{
    char fname[MAX_PATH];
    char *names[3] = {NULL, NULL, NULL};
    char *p, *dir;
    int i, len;
    /* /aaa/bbb/ccc/ddd.mp3
     * dir  <--q    names[0]
     */

    /* assuming file name starts with '/' */
    rb->strcpy(temp_buf, current.mp3_file);
    /* get file name and remove extension */
    names[0] = rb->strrchr(temp_buf, '/')+1;
    if ((p = rb->strrchr(names[0], '.')) != NULL)
        *p = 0;
    if (current.id3->title && rb->strcmp(names[0], current.id3->title))
    {
        rb->strlcpy(fname, current.id3->title, sizeof(fname));
        rb->fix_path_part(fname, 0, sizeof(fname) - 1);
        names[1] = fname;
    }

    dir = temp_buf;
    p = names[0]-1;
    do {
        int n;
        *p = 0;
        for (n = 0; ; n++)
        {
            if (n == 0)
            {
                len = rb->snprintf(current.chord_file, MAX_PATH, "%s%s/",
                                    base_dir, dir);
            }
            else if (n == 1)
            {
                /* check file in subfolder named prefs.chord_directory
                 * in the directory of mp3 file. */
                if (prefs.chord_directory[0] == '/')
                {
                    len = rb->snprintf(current.chord_file, MAX_PATH, "%s%s/",
                                        dir, prefs.chord_directory);
                }
                else
                    continue;
            }
            else
                break;
            DEBUGF("check file in %s\n", current.chord_file);
            if (!rb->dir_exists(current.chord_file))
                continue;
            for (current.type = 0; current.type < NUM_TYPES; current.type++)
            {
                for (i = 0; names[i] != NULL; i++)
                {
                    rb->snprintf(&current.chord_file[len], MAX_PATH-len,
                            "%s%s", names[i], extentions[current.type]);
                    if (rb->file_exists(current.chord_file))
                    {
                        DEBUGF("found: `%s'\n", current.chord_file);
                        return true;
                    }
                }
            }
        }
    } while ((p = rb->strrchr(dir, '/')) != NULL);
    return false;
}

/* return true if a chord file is found */
static bool find_chord_file(void)
{
    reset_current_data();

    DEBUGF("find chord file for `%s'\n", current.mp3_file);
    /* find .chord file */
    if (find_chord_file_helper(""))
        return true;
    if (prefs.chord_directory[0] == '/' && rb->dir_exists(prefs.chord_directory))
    {
        if (find_chord_file_helper(prefs.chord_directory))
            return true;
    }

    current.chord_file[0] = 0;
    return false;
}

/*******************************
 * Load file.
 *******************************/

/* check tag format and calculate value of the tag.
 * supported tag: ti, ar, offset
 * supported format of time tag: [mm:ss], [mm:ss.xx], [mm:ss.xxx]
 * returns value of timega if tag is time tag, -1 if tag is supported tag,
 * -10 otherwise.
 */
static char *parse_int(char *ptr, int *val)
{
    *val = rb->atoi(ptr);
    while (isdigit(*ptr)) ptr++;
    return ptr;
}
static long get_time_value(char *tag, bool read_id_tags, off_t file_offset)
{
    long time;
    char *ptr;
    int val;

    if (read_id_tags)
    {
        if (!rb->strncmp(tag, "ti:", 3))
        {
            if (!current.id3->title || rb->strcmp(&tag[3], current.id3->title))
                current.title = chord_buffer_add(&tag[3], false);
            return -1;
        }
        if (!rb->strncmp(tag, "ar:", 3))
        {
            if (!current.id3->artist || rb->strcmp(&tag[3], current.id3->artist))
                current.artist = chord_buffer_add(&tag[3], false);
            return -1;
        }
        if (!rb->strncmp(tag, "offset:", 7))
        {
            current.offset = rb->atoi(&tag[7]);
            current.offset_file_offset = file_offset;
            return -1;
        }
    }

    /* minute */
    ptr = parse_int(tag, &val);
    if (ptr-tag < 1 || ptr-tag > 2 || *ptr != ':')
        return -10;
    time = val * 60000;
    /* second */
    tag = ptr+1;
    ptr = parse_int(tag, &val);
    if (ptr-tag != 2 || (*ptr != '.' && *ptr != ':' && *ptr != '\0'))
        return -10;
    time += val * 1000;

    if (*ptr != '\0')
    {
        /* milliseccond */
        tag = ptr+1;
        ptr = parse_int(tag, &val);
        if (ptr-tag < 2 || ptr-tag > 3 || *ptr != '\0')
            return -10;
        time += ((ptr-tag)==3 ?val: val*10);
    }

    return time;
}

/* format:
 * [time tag]line
 * [time tag]...[time tag]line
 * [time tag]<word time tag>word<word time tag>...<word time tag>
 */
static bool parse_chord_line(char *line, off_t file_offset)
{
    struct chord_line *chord_line = NULL, *first_chord_line = NULL;
    long time, time_start;
    char *str, *tagstart, *tagend;
    struct chord_word *chord_word;
    int nword = 0;

    /* parse [time tag]...[time tag] type tags */
    str = line;
    while (1)
    {
        if (*str != '[') break;
        tagend = rb->strchr(str, ']');
        if (tagend == NULL) break;
        *tagend = 0;
        time = get_time_value(str+1, !chord_line, file_offset);
        *tagend++ = ']';
        if (time < 0)
            break;
        chord_line = alloc_buf(sizeof(struct chord_line));
        if (chord_line == NULL)
            return false;
        if (!first_chord_line)
            first_chord_line = chord_line;
        chord_line->file_offset = file_offset;
        chord_line->time_start = (time/10)*10;
        chord_line->old_time_start = chord_line->time_start;
        add_chord_line(chord_line, NULL);
        file_offset += (intptr_t)tagend - (intptr_t)str;
        str = tagend;
    }
    if (!first_chord_line)
        return true; /* no time tag in line */

    chord_line = first_chord_line;
    if (chord_buffer_add("", false) == NULL)
        return false;

    /* parse <word time tag>...<word time tag> type tags */
    /* [time tag]...[time tag]line type tags share chord_line->words and can't
     * use chord_line->words->timestart. use chord_line->time_start instead. */
    time_start = -1;
    tagstart = str;
    while (*tagstart)
    {
        tagstart = rb->strchr(tagstart, '<');
        if (!tagstart) break;
        tagend = rb->strchr(tagstart, '>');
        if (!tagend) break;
        *tagend = 0;
        time = get_time_value(tagstart+1, false,
                                file_offset + ((intptr_t)tagstart - (intptr_t)str));
        *tagend++ = '>';
        if (time < 0)
        {
            tagstart++;
            continue;
        }
        *tagstart = 0;
        /* found word time tag. */
        if (*str || time_start != -1)
        {
            if ((chord_word = new_chord_word(time_start, str, true)) == NULL)
                return false;
            nword++;
        }
        file_offset += (intptr_t)tagend - (intptr_t)str;
        tagstart = str = tagend;
        time_start = time;
    }
    if ((chord_word = new_chord_word(time_start, str, true)) == NULL)
        return false;
    nword++;

    /* duplicate chord_lines */
    while (chord_line)
    {
        chord_line->nword = nword;
        chord_line->words = chord_word;
        chord_line = chord_line->next;
    }

    return true;
}

static void load_chord_file(void)
{
    char utf8line[MAX_LINE_LEN*3];
    int fd;
    int encoding = prefs.encoding;
    bool (*line_parser)(char *line, off_t) = NULL;
    off_t file_offset, readsize;

    switch(current.type)
    {
        case CHORD:
            line_parser = parse_chord_line;
            break;
        default:
            return;
    }

    fd = rb->open(current.chord_file, O_RDONLY);
    if (fd < 0) return;

    {
        /* check encoding */
        #define BOM "\xef\xbb\xbf"
        #define BOM_SIZE 3
        unsigned char header[BOM_SIZE];
        unsigned char* (*utf_decode)(const unsigned char *,
                                     unsigned char *, int) = NULL;
        rb->read(fd, header, BOM_SIZE);
        if (!rb->memcmp(header, BOM, BOM_SIZE))      /* UTF-8 */
        {
            encoding = UTF_8;
        }
        else if (!rb->memcmp(header, "\xff\xfe", 2)) /* UTF-16LE */
        {
            utf_decode = rb->utf16LEdecode;
        }
        else if (!rb->memcmp(header, "\xfe\xff", 2)) /* UTF-16BE */
        {
            utf_decode = rb->utf16BEdecode;
        }
        else
        {
            rb->lseek(fd, 0, SEEK_SET);
        }

        if (utf_decode)
        {
            /* convert encoding of file from UTF-16 to UTF-8 */
            char temp_file[MAX_PATH];
            int fe;
            rb->lseek(fd, 2, SEEK_SET);
            rb->snprintf(temp_file, MAX_PATH, "%s~", current.chord_file);
            fe = rb->creat(temp_file, 0666);
            if (fe < 0)
            {
                rb->close(fd);
                return;
            }
            rb->write(fe, BOM, BOM_SIZE);
            while ((readsize = rb->read(fd, temp_buf, MAX_LINE_LEN)) > 0)
            {
                char *end = utf_decode(temp_buf, utf8line, readsize/2);
                rb->write(fe, utf8line, end-utf8line);
            }
            rb->close(fe);
            rb->close(fd);
            rb->remove(current.chord_file);
            rb->rename(temp_file, current.chord_file);
            fd = rb->open(current.chord_file, O_RDONLY);
            if (fd < 0) return;
            rb->lseek(fd, BOM_SIZE, SEEK_SET); /* skip bom */
            encoding = UTF_8;
        }
    }

    file_offset = rb->lseek(fd, 0, SEEK_CUR); /* used in line_parser */
    while ((readsize = rb->read_line(fd, temp_buf, MAX_LINE_LEN)) > 0)
    {
        /* note: parse_snc_line() reads temp_buf for native data. */
        rb->iso_decode(temp_buf, utf8line, encoding, readsize+1);
        if (!line_parser(utf8line, file_offset))
            break;
        file_offset += readsize;
    }
    rb->close(fd);

    current.loaded_chord = true;
    calc_brpos(NULL, 0);
    init_time_tag();

    return;
}

#ifdef CHORD_SUPPORT_ID3
/*******************************
 * read chords from id3
 *******************************/
static unsigned long unsync(unsigned long b0, unsigned long b1,
                            unsigned long b2, unsigned long b3)
{
    return (((long)(b0 & 0x7F) << (3*7)) |
            ((long)(b1 & 0x7F) << (2*7)) |
            ((long)(b2 & 0x7F) << (1*7)) |
            ((long)(b3 & 0x7F) << (0*7)));
}

static unsigned long bytes2int(unsigned long b0, unsigned long b1,
                               unsigned long b2, unsigned long b3)
{
    return (((long)(b0 & 0xFF) << (3*8)) |
            ((long)(b1 & 0xFF) << (2*8)) |
            ((long)(b2 & 0xFF) << (1*8)) |
            ((long)(b3 & 0xFF) << (0*8)));
}

static int unsynchronize(char* tag, int len, bool *ff_found)
{
    int i;
    unsigned char c;
    unsigned char *rp, *wp;
    bool _ff_found = false;
    if(ff_found) _ff_found = *ff_found;

    wp = rp = (unsigned char *)tag;

    rp = (unsigned char *)tag;
    for(i = 0; i<len; i++) {
        /* Read the next byte and write it back, but don't increment the
           write pointer */
        c = *rp++;
        *wp = c;
        if(_ff_found) {
            /* Increment the write pointer if it isn't an unsynch pattern */
            if(c != 0)
                wp++;
            _ff_found = false;
        } else {
            if(c == 0xff)
                _ff_found = true;
            wp++;
        }
    }
    if(ff_found) *ff_found = _ff_found;
    return (intptr_t)wp - (intptr_t)tag;
}

static int read_unsynched(int fd, void *buf, int len, bool *ff_found)
{
    int i;
    int rc;
    int remaining = len;
    char *wp;

    wp = buf;

    while(remaining) {
        rc = rb->read(fd, wp, remaining);
        if(rc <= 0)
            return rc;

        i = unsynchronize(wp, remaining, ff_found);
        remaining -= i;
        wp += i;
    }

    return len;
}

static unsigned char* utf8cpy(const unsigned char *src,
                              unsigned char *dst, int count)
{
    rb->strlcpy(dst, src, count+1);
    return dst+rb->strlen(dst);
}

static void parse_id3v2(int fd)
{
    int minframesize;
    int size;
    long framelen;
    char header[10];
    char tmp[8];
    unsigned char version;
    int bytesread = 0;
    unsigned char global_flags;
    int flags;
    bool global_unsynch = false;
    bool global_ff_found = false;
    bool unsynch = false;
    int rc;
    enum {NOLT, SYLT, USLT} type = NOLT;

    /* Bail out if the tag is shorter than 10 bytes */
    if(current.id3->id3v2len < 10)
        return;

    /* Read the ID3 tag version from the header */
    if(10 != rb->read(fd, header, 10))
        return;

    /* Get the total ID3 tag size */
    size = current.id3->id3v2len - 10;

    version = current.id3->id3version;
    switch ( version )
    {
        case ID3_VER_2_2:
            minframesize = 8;
            break;

        case ID3_VER_2_3:
            minframesize = 12;
            break;

        case ID3_VER_2_4:
            minframesize = 12;
            break;

        default:
            /* unsupported id3 version */
            return;
    }

    global_flags = header[5];

    /* Skip the extended header if it is present */
    if(global_flags & 0x40) {

        if(version == ID3_VER_2_3) {
            if(10 != rb->read(fd, header, 10))
                return;
            /* The 2.3 extended header size doesn't include the header size
               field itself. Also, it is not unsynched. */
            framelen =
                bytes2int(header[0], header[1], header[2], header[3]) + 4;

            /* Skip the rest of the header */
            rb->lseek(fd, framelen - 10, SEEK_CUR);
        }

        if(version >= ID3_VER_2_4) {
            if(4 != rb->read(fd, header, 4))
                return;

            /* The 2.4 extended header size does include the entire header,
               so here we can just skip it. This header is unsynched. */
            framelen = unsync(header[0], header[1],
                              header[2], header[3]);

            rb->lseek(fd, framelen - 4, SEEK_CUR);
        }
    }

    /* Is unsynchronization applied? */
    if(global_flags & 0x80) {
        global_unsynch = true;
    }

    /* We must have at least minframesize bytes left for the
     * remaining frames to be interesting */
    while (size >= minframesize) {
        flags = 0;

        /* Read frame header and check length */
        if(version >= ID3_VER_2_3) {
            if(global_unsynch && version <= ID3_VER_2_3)
                rc = read_unsynched(fd, header, 10, &global_ff_found);
            else
                rc = rb->read(fd, header, 10);
            if(rc != 10)
                return;
            /* Adjust for the 10 bytes we read */
            size -= 10;

            flags = bytes2int(0, 0, header[8], header[9]);

            if (version >= ID3_VER_2_4) {
                framelen = unsync(header[4], header[5],
                                  header[6], header[7]);
            } else {
                /* version .3 files don't use synchsafe ints for
                 * size */
                framelen = bytes2int(header[4], header[5],
                                     header[6], header[7]);
            }
        } else {
            if(6 != rb->read(fd, header, 6))
                return;
            /* Adjust for the 6 bytes we read */
            size -= 6;

            framelen = bytes2int(0, header[3], header[4], header[5]);
        }

        if(framelen == 0){
            if (header[0] == 0 && header[1] == 0 && header[2] == 0)
                return;
            else
                continue;
        }

        unsynch = false;

        if(flags)
        {
            if (version >= ID3_VER_2_4) {
                if(flags & 0x0040) { /* Grouping identity */
                    rb->lseek(fd, 1, SEEK_CUR); /* Skip 1 byte */
                    framelen--;
                }
            } else {
                if(flags & 0x0020) { /* Grouping identity */
                    rb->lseek(fd, 1, SEEK_CUR); /* Skip 1 byte */
                    framelen--;
                }
            }

            if(flags & 0x000c) /* Compression or encryption */
            {
                /* Skip it */
                size -= framelen;
                rb->lseek(fd, framelen, SEEK_CUR);
                continue;
            }

            if(flags & 0x0002) /* Unsynchronization */
                unsynch = true;

            if (version >= ID3_VER_2_4) {
                if(flags & 0x0001) { /* Data length indicator */
                    if(4 != rb->read(fd, tmp, 4))
                        return;

                    /* We don't need the data length */
                    framelen -= 4;
                }
            }
        }

        if (framelen == 0)
            continue;

        if (framelen < 0)
            return;

        if(!rb->memcmp( header, "SLT", 3 ) ||
           !rb->memcmp( header, "SYLT", 4 ))
        {
            /* found a supported tag */
            type = SYLT;
            break;
        }
        else if(!rb->memcmp( header, "ULT", 3 ) ||
                !rb->memcmp( header, "USLT", 4 ))
        {
            /* found a supported tag */
            type = USLT;
            break;
        }
        else
        {
            /* not a supported tag*/
            if(global_unsynch && version <= ID3_VER_2_3) {
                size -= read_unsynched(fd, chord_buffer, framelen, &global_ff_found);
            } else {
                size -= framelen;
                if( rb->lseek(fd, framelen, SEEK_CUR) == -1 )
                    return;
            }
        }
    }
    if(type == NOLT)
        return;

    int encoding = 0, chsiz;
    char *tag, *p, utf8line[MAX_LINE_LEN*3];
    unsigned char* (*utf_decode)(const unsigned char *,
                                 unsigned char *, int) = NULL;
    /* use middle of chord_buffer to store tag data. */
    if(framelen >= CHORD_BUFFER_SIZE/3)
        framelen = CHORD_BUFFER_SIZE/3-1;
    tag = chord_buffer+CHORD_BUFFER_SIZE*2/3-framelen-1;
    if(global_unsynch && version <= ID3_VER_2_3)
        bytesread = read_unsynched(fd, tag, framelen, &global_ff_found);
    else
        bytesread = rb->read(fd, tag, framelen);

    if( bytesread != framelen )
        return;

    if(unsynch || (global_unsynch && version >= ID3_VER_2_4))
        bytesread = unsynchronize(tag, bytesread, NULL);

    tag[bytesread] = 0;
    encoding = tag[0];
    p = tag;
    /* skip some data */
    if(type == SYLT) {
        p += 6;
    } else {
        p += 4;
    }

    /* check encoding and skip content descriptor */
    switch (encoding) {
        case 0x01: /* Unicode with or without BOM */
        case 0x02:

            /* Now check if there is a BOM
               (zero-width non-breaking space, 0xfeff)
               and if it is in little or big endian format */
            if(!rb->memcmp(p, "\xff\xfe", 2)) { /* Little endian? */
                utf_decode = rb->utf16LEdecode;
            } else if(!rb->memcmp(p, "\xfe\xff", 2)) { /* Big endian? */
                utf_decode = rb->utf16BEdecode;
            } else
                utf_decode = NULL;

            encoding = NUM_CODEPAGES;
            do {
                size = p[0] | p[1];
                p += 2;
            } while(size);
            chsiz = 2;
            break;

        default:
            utf_decode = utf8cpy;
            if(encoding == 0x03) /* UTF-8 encoded string */
                encoding = UTF_8;
            else
                encoding = prefs.encoding;
            p += rb->strlen(p)+1;
            chsiz = 1;
            break;
    }
    if(encoding == NUM_CODEPAGES)
    {
        /* check if there is a BOM */
        if(!rb->memcmp(p, "\xff\xfe", 2)) { /* Little endian? */
            utf_decode = rb->utf16LEdecode;
            p += 2;
        } else if(!rb->memcmp(p, "\xfe\xff", 2)) { /* Big endian? */
            utf_decode = rb->utf16BEdecode;
            p += 2;
        } else if(!utf_decode) {
            /* If there is no BOM (which is a specification violation),
               let's try to guess it. If one of the bytes is 0x00, it is
               probably the most significant one. */
            if(p[1] == 0)
                utf_decode = rb->utf16LEdecode;
            else
                utf_decode = rb->utf16BEdecode;
        }
    }
    bytesread -= (intptr_t)p - (intptr_t)tag;
    tag = p;

    while ( bytesread > 0
        && chord_buffer_used+bytesread < CHORD_BUFFER_SIZE*2/3
        && CHORD_BUFFER_SIZE*2/3 < chord_buffer_end)
    {
        bool is_crlf = false;
        struct chord_line *chord_line = alloc_buf(sizeof(struct chord_line));
        if(!chord_line)
            break;
        chord_line->file_offset = -1;
        if(type == USLT)
        {
            /* replace 0x0a and 0x0d with 0x00 */
            p = tag;
            while(1) {
                utf_decode(p, tmp, 2);
                if(!tmp[0]) break;
                if(tmp[0] == 0x0d || tmp[0] == 0x0a)
                {
                    if(tmp[0] == 0x0d && tmp[1] == 0x0a)
                        is_crlf = true;
                    p[0] = 0;
                    p[chsiz-1] = 0;
                    break;
                }
                p += chsiz;
            }
        }
        if(encoding == NUM_CODEPAGES)
        {
            unsigned char* utf8 = utf8line;
            p = tag;
            do {
                utf8 = utf_decode(p, utf8, 1);
                p += 2;
            } while(*(utf8-1));
        }
        else
        {
            size = rb->strlen(tag)+1;
            rb->iso_decode(tag, utf8line, encoding, size);
            p = tag+size;
        }

        if(type == SYLT) { /* timestamp */
            chord_line->time_start = bytes2int(p[0], p[1], p[2], p[3]);
            chord_line->old_time_start = chord_line->time_start;
            p += 4;
            utf_decode(p, tmp, 1);
            if(tmp[0] == 0x0a)
                p += chsiz;
        } else { /* USLT */
            chord_line->time_start = 0;
            chord_line->old_time_start = -1;
            if(is_crlf) p += chsiz;
        }
        bytesread -= (intptr_t)p - (intptr_t)tag;
        tag = p;
        if(!add_chord_line(chord_line, utf8line))
            break;
    }

    current.type = ID3_SYLT-SYLT+type;
    rb->strcpy(current.chord_file, current.mp3_file);

    current.loaded_chord = true;
    calc_brpos(NULL, 0);
    init_time_tag();

    return;
}

static bool read_id3(void)
{
    int fd;

    if(current.id3->codectype != AFMT_MPA_L1
    && current.id3->codectype != AFMT_MPA_L2
    && current.id3->codectype != AFMT_MPA_L3)
        return false;

    fd = rb->open(current.mp3_file, O_RDONLY);
    if(fd < 0) return false;
    current.loaded_chord = false;
    parse_id3v2(fd);
    rb->close(fd);
    return current.loaded_chord;
}
#endif /* CHORD_SUPPORT_ID3 */

/*******************************
 * Display information
 *******************************/
static void display_state(void)
{
    const char *str = NULL;

    if (AUDIO_STOP)
        str = "Audio Stopped";
    else if (current.found_chord)
    {
        if (!current.loaded_chord)
            str = "Loading chords";
        else if (!current.ll_head)
            str = "No chords";
    }

    const char *info = NULL;

    if (AUDIO_PLAY && prefs.display_title)
    {
        char *title = (current.title? current.title: current.id3->title);
        char *artist = (current.artist? current.artist: current.id3->artist);

        if (artist != NULL && title != NULL)
        {
            rb->snprintf(temp_buf, MAX_LINE_LEN, "%s/%s", title, artist);
            info = temp_buf;
        }
        else if (title != NULL)
            info = title;
        else if (current.mp3_file[0] == '/')
            info = rb->strrchr(current.mp3_file, '/')+1;
        else
            info = "(no info)";
    }

    int w, h;
    struct screen* display;
    FOR_NB_SCREENS(i)
    {
        display = rb->screens[i];
        display->set_viewport(&vp_info[i]);
        display->clear_viewport();
        if (info)
            display->puts_scroll(0, 0, info);
        if (str)
        {
            display->set_viewport(&vp_chords[i]);
            display->clear_viewport();
            display->getstringsize(str, &w, &h);
            if (vp_chords[i].width - w < 0)
                display->puts_scroll(0, vp_chords[i].height/font_ui_height/2,
                                     str);
            else
                display->putsxy((vp_chords[i].width - w)*prefs.align/2,
                                (vp_chords[i].height-font_ui_height)/2, str);
            display->set_viewport(&vp_info[i]);
        }
        display->update_viewport();
        display->set_viewport(NULL);
    }
}

static void display_time(void)
{
    rb->snprintf(temp_buf, MAX_LINE_LEN, "%ld:%02ld/%ld:%02ld",
                            current.elapsed/60000, (current.elapsed/1000)%60,
                            current.length/60000, (current.length)/1000%60);
    int y = (prefs.display_title? font_ui_height:0);
    FOR_NB_SCREENS(i)
    {
        struct screen* display = rb->screens[i];
        display->set_viewport(&vp_info[i]);
        display->setfont(FONT_SYSFIXED);
        display->putsxy(0, y, temp_buf);
        rb->gui_scrollbar_draw(display, 0, y+SYSFONT_HEIGHT+1,
                               vp_info[i].width, SYSFONT_HEIGHT-2,
                               current.length, 0, current.elapsed, HORIZONTAL);
        display->update_viewport_rect(0, y, vp_info[i].width, SYSFONT_HEIGHT*2);
        display->setfont(uifont);
        display->set_viewport(NULL);
    }
}

/*******************************
 * Display chords
 *******************************/
static inline void set_to_default(struct screen *display)
{
#if (LCD_DEPTH > 1)
#ifdef HAVE_REMOTE_LCD
    if (display->screen_type != SCREEN_REMOTE)
#endif
        display->set_foreground(prefs.active_color);
#endif
    display->set_drawmode(DRMODE_SOLID);
}
static inline void set_to_active(struct screen *display)
{
#if (LCD_DEPTH > 1)
#ifdef HAVE_REMOTE_LCD
    if (display->screen_type == SCREEN_REMOTE)
        display->set_drawmode(DRMODE_INVERSEVID);
    else
#endif
    {
        display->set_foreground(prefs.active_color);
        display->set_drawmode(DRMODE_SOLID);
    }
#else /* LCD_DEPTH == 1 */
    display->set_drawmode(DRMODE_INVERSEVID);
#endif
}
static inline void set_to_inactive(struct screen *display)
{
#if (LCD_DEPTH > 1)
#ifdef HAVE_REMOTE_LCD
    if (display->screen_type != SCREEN_REMOTE)
#endif
        display->set_foreground(prefs.inactive_color);
#endif
    display->set_drawmode(DRMODE_SOLID);
}

static int display_chord_line(struct chord_line *chord_line, int ypos, int i)
{
    struct screen *display = rb->screens[i];
    struct chord_word *chord_word;
    struct chord_brpos *chord_brpos;
    long time_start, time_end, time_elapsed, elapsed;
    int count, width, nword;
    int xpos;
    const char *str;
    bool active_line;

    if (!prefs.autoscroll)
        time_elapsed = current.scroll;
    else
        time_elapsed = current.elapsed;
    time_start = get_time_start(chord_line);
    time_end = get_time_start(chord_line->next);
    active_line = (time_start <= time_elapsed
                    && time_end > time_elapsed);

    if (!chord_line->width)
    {
        /* empty line. draw bar during interval. */
        long rin = time_elapsed - time_start;
        long len = time_end - time_start;
        if (current.wipe && active_line && len >= 3500)
        {
            elapsed = rin * vp_chords[i].width / len;
            set_to_inactive(display);
            display->fillrect(elapsed, ypos+font_ui_height/4+1,
                 vp_chords[i].width-elapsed-1, font_ui_height/2-2);
            set_to_active(display);
            display->drawrect(0, ypos+font_ui_height/4,
                              vp_chords[i].width, font_ui_height/2);
            display->fillrect(1, ypos+font_ui_height/4+1,
                              elapsed-1, font_ui_height/2-2);
            set_to_default(display);
        }
        return ypos + font_ui_height;
    }

    chord_brpos = calc_brpos(chord_line, i);
    /* initialize line */
    xpos = (vp_chords[i].width - chord_brpos->width)*prefs.align/2;
    count = 0;
    width = 0;

    active_line = active_line || !prefs.active_one_line;
    nword = chord_line->nword-1;
    chord_word = chord_line->words + nword;
    str = chord_word->word;
    /* only time_start of first word could be -1 */
    if (chord_word->time_start != -1)
        time_end = get_word_time_start(chord_word);
    else
        time_end = time_start;
    do {
        time_start = time_end;
        if (nword > 0)
            time_end = get_word_time_start(chord_word-1);
        else
            time_end = get_time_start(chord_line->next);

        if (time_start > time_elapsed || !active_line)
        {
            /* inactive */
            elapsed = 0;
        }
        else if (!current.wipe || time_end <= time_elapsed)
        {
            /* active whole word */
            elapsed = chord_word->width;
        }
        else
        {
            /* wipe word */
            long rin = time_elapsed - time_start;
            long len = time_end - time_start;
            elapsed = rin * chord_word->width / len;
        }

        int word_count = chord_word->count;
        int word_width = chord_word->width;
        set_to_active(display);
        while (word_count > 0 && word_width > 0)
        {
            int c = chord_brpos->count - count;
            int w = chord_brpos->width - width;
            if (c > word_count || w > word_width)
            {
                c = word_count;
                w = word_width;
            }
            if (prefs.autoscroll)
            {
                if (elapsed <= 0)
                {
                    set_to_inactive(display);
                }
                else if (elapsed < w)
                {
                    /* wipe text */
                    display->fillrect(xpos, ypos, elapsed, font_ui_height);
                    set_to_inactive(display);
                    display->fillrect(xpos+elapsed, ypos,
                                      w-elapsed, font_ui_height);
#if (LCD_DEPTH > 1)
#ifdef HAVE_REMOTE_LCD
                    if (display->screen_type == SCREEN_REMOTE)
                        display->set_drawmode(DRMODE_INVERSEVID);
                    else
#endif
                        display->set_drawmode(DRMODE_BG);
#else
                    display->set_drawmode(DRMODE_INVERSEVID);
#endif
                }
            }
            rb->strlcpy(temp_buf, str, c+1);
            display->putsxy(xpos, ypos, temp_buf);
            str += c;
            xpos += w;
            count += c;
            width += w;
            word_count -= c;
            word_width -= w;
            elapsed -= w;
            if (count >= chord_brpos->count || width >= chord_brpos->width)
            {
                /* prepare for next line */
                chord_brpos++;
                str = chord_skip_space(str);
                xpos = (vp_chords[i].width - chord_brpos->width)*prefs.align/2;
                ypos += font_ui_height;
                count = 0;
                width = 0;
            }
        }
        chord_word--;
    } while (nword--);
    set_to_default(display);
    return ypos;
}

static void display_chords(void)
{
    long time_start, time_end, time_elapsed, rin, len;
    int nline[NB_SCREENS] = {0};
    struct chord_line *chord_center = current.ll_head;

    if (!chord_center) return;

    if (!prefs.autoscroll)
        time_elapsed = current.scroll;
    else
        time_elapsed = current.elapsed;

    while (get_time_start(chord_center->next) <= time_elapsed)
    {
        nline[SCREEN_MAIN] += chord_center->nline[SCREEN_MAIN];
#ifdef HAVE_REMOTE_LCD
        nline[SCREEN_REMOTE] += chord_center->nline[SCREEN_REMOTE];
#endif
        chord_center = chord_center->next;
    }

    time_start = get_time_start(chord_center);
    time_end = get_time_start(chord_center->next);
    rin = time_elapsed - time_start;
    len = time_end - time_start;

    struct screen *display;
    FOR_NB_SCREENS(i)
    {
        display = rb->screens[i];
        /* display current line at the center of the viewport */
        display->set_viewport(&vp_chords[i]);
        display->clear_viewport();

        struct chord_line *chord_line;
        int y, ypos = 0, nblines = vp_chords[i].height/font_ui_height;
        y = (nblines-1)/2;
        if (rin < 0)
        {
            /* time_elapsed < time of first chord */
            if (!current.wipe)
                ypos = (time_start - time_elapsed)
                            * font_ui_height / time_start;
            else
                y++;
        }
        else if (len > 0)
        {
            if (!current.wipe)
                ypos = - rin * chord_center->nline[i] * font_ui_height / len;
            else
            {
                long elapsed = rin * chord_center->width / len;
                struct chord_brpos *chord_brpos = calc_brpos(chord_center, i);
                while (elapsed > chord_brpos->width)
                {
                    elapsed -= chord_brpos->width;
                    y--;
                    chord_brpos++;
                }
            }
        }

        /* find first line to display */
        y -= nline[i];
        chord_line = current.ll_head;
        while (y < -chord_line->nline[i])
        {
            y += chord_line->nline[i];
            chord_line = chord_line->next;
        }

        ypos += y*font_ui_height;
        while (chord_line && ypos < vp_chords[i].height)
        {
            ypos = display_chord_line(chord_line, ypos, i);
            chord_line = chord_line->next;
        }
        if (!chord_line && ypos < vp_chords[i].height && prefs.autoscroll)
            display->putsxy(0, ypos, "[end]");

        display->update_viewport();
        display->set_viewport(NULL);
    }
}

/*******************************
 * Browse chords and edit time.
 *******************************/
/* point playing line in chords */
static enum themable_icons get_icon(int selected, void * data)
{
    (void) data;
    struct chord_line *chord_line = get_chord_line(selected);
    if (chord_line)
    {
        long time_start = get_time_start(chord_line);
        long time_end = get_time_start(chord_line->next);
        long elapsed = current.id3->elapsed;
        if (time_start <= elapsed && time_end > elapsed)
            return Icon_Moving;
    }
    return Icon_NOICON;
}
static const char *get_chord_timeline(int selected, void *data,
                                    char *buffer, size_t buffer_len)
{
    (void) data;
    struct chord_line *chord_line = get_chord_line(selected);
    if (chord_line)
    {
        format_time_tag(temp_buf, get_time_start(chord_line));
        rb->snprintf(buffer, buffer_len, "[%s]%s",
                     temp_buf, get_chord_str(chord_line));
        return buffer;
    }
    return NULL;
}

static void save_changes(void)
{
    char new_file[MAX_PATH], *p;
    bool success = false;
    int fd, fe;
    if (!current.changed_chord)
        return;
    rb->splash(HZ/2, "Saving changes...");
    if (current.type > NUM_TYPES)
    {
        /* save changes to new .chord file */
        rb->strcpy(new_file, current.chord_file);
        p = rb->strrchr(new_file, '.');
        rb->strcpy(p, extentions[CHORD]);
    }
    else
    {
        /* file already exists. use temp file. */
        rb->snprintf(new_file, MAX_PATH, "%s~", current.chord_file);
    }
    fd = rb->creat(new_file, 0666);
    fe = rb->open(current.chord_file, O_RDONLY);
    if (fd >= 0 && fe >= 0)
    {
        struct chord_line *chord_line, *temp_chord;
        off_t curr = 0, next = 0, size = 0, offset = 0;
        for (chord_line = current.ll_head; chord_line;
            chord_line = chord_line->next)
        {
            /* apply offset and set old_time_start -1 to indicate
               that time tag is not saved yet. */
            chord_line->time_start = get_time_start(chord_line);
            chord_line->old_time_start = -1;
        }
        current.offset = 0;
        if (current.type > NUM_TYPES)
        {
            curr = -1;
            rb->write(fd, BOM, BOM_SIZE);
        }
        else
            size = rb->ffilesize(fe);
        while (curr < size)
        {
            /* find offset of next tag */
            chord_line = NULL;
            for (temp_chord = current.ll_head, next = size;
                temp_chord; temp_chord = temp_chord->next)
            {
                offset = temp_chord->file_offset;
                if (offset < next && temp_chord->old_time_start == -1)
                {
                    chord_line = temp_chord;
                    next = offset;
                    if (offset <= curr) break;
                }
            }
            offset = current.offset_file_offset;
            if (offset >= 0 && offset < next)
            {
                chord_line = NULL;
                next = offset;
                current.offset_file_offset = -1;
            }
            if (next > curr)
            {
                if (curr == -1) curr = 0;
                /* copy before the next tag */
                while (curr < next)
                {
                    ssize_t count = next-curr;
                    if (count > MAX_LINE_LEN)
                        count = MAX_LINE_LEN;
                    if (rb->read(fe, temp_buf, count)!=count)
                        break;
                    rb->write(fd, temp_buf, count);
                    curr += count;
                }
                if (curr < next || curr >= size) break;
            }
            /* write tag to new file and skip tag in backup */
            if (chord_line != NULL)
            {
                chord_line->file_offset = rb->lseek(fd, 0, SEEK_CUR);
                chord_line->old_time_start = chord_line->time_start;
                long t = chord_line->time_start;
                if (current.type == CHORD)
                {
                    format_time_tag(temp_buf, t);
                    rb->fdprintf(fd, "[%s]", temp_buf);
                }
                if (next == -1)
                {
                    rb->fdprintf(fd, "%s\n", get_chord_str(chord_line));
                }
            }
            if (current.type == CHORD)
            {
                /* skip both time tag and offset tag */
                while (curr++<size && rb->read(fe, temp_buf, 1)==1)
                    if (temp_buf[0]==']') break;
            }
        }
        success = (curr>=size);
    }
    if (fe >= 0) rb->close(fe);
    if (fd >= 0) rb->close(fd);

    if (success)
    {
        if (current.type > NUM_TYPES)
        {
            current.type = CHORD;
            rb->strcpy(current.chord_file, new_file);
        }
        else
        {
            rb->remove(current.chord_file);
            rb->rename(new_file, current.chord_file);
        }
    }
    else
    {
        rb->remove(new_file);
        rb->splash(HZ, "Could not save changes.");
    }
    rb->reload_directory();
    current.changed_chord = false;
}
static int timetag_editor(void)
{
    struct gui_synclist gui_editor;
    struct chord_line *chord_line;
    bool exit = false;
    int button, idx, selected = 0;

    if (current.id3 == NULL || !current.ll_head)
    {
        rb->splash(HZ, "No chords");
        return CHORD_GOTO_MAIN;
    }

    get_chord_line(-1); /* initialize static variables */

    for (chord_line = current.ll_head, idx = 0;
        chord_line; chord_line = chord_line->next, idx++)
    {
        long time_start = get_time_start(chord_line);
        long time_end = get_time_start(chord_line->next);
        long elapsed = current.id3->elapsed;
        if (time_start <= elapsed && time_end > elapsed)
            selected = idx;
    }

    rb->gui_synclist_init(&gui_editor, &get_chord_timeline, NULL, false, 1, NULL);
    rb->gui_synclist_set_nb_items(&gui_editor, current.n_chord_line);
    rb->gui_synclist_set_icon_callback(&gui_editor, get_icon);
    rb->gui_synclist_set_title(&gui_editor, "Timetag Editor",
                               Icon_Menu_functioncall);
    rb->gui_synclist_select_item(&gui_editor, selected);
    rb->gui_synclist_draw(&gui_editor);

    while (!exit)
    {
        button = rb->get_action(CONTEXT_TREE, TIMEOUT_BLOCK);
        if (rb->gui_synclist_do_button(&gui_editor, &button))
            continue;

        switch (button)
        {
            case ACTION_STD_OK:
                idx = rb->gui_synclist_get_sel_pos(&gui_editor);
                chord_line = get_chord_line(idx);
                if (chord_line)
                {
                    set_time_start(chord_line, current.id3->elapsed-500);
                    rb->gui_synclist_draw(&gui_editor);
                }
                break;
            case ACTION_STD_CONTEXT:
                idx = rb->gui_synclist_get_sel_pos(&gui_editor);
                chord_line = get_chord_line(idx);
                if (chord_line)
                {
                    long temp_time = get_time_start(chord_line);
                    if (chord_set_time(get_chord_str(chord_line), NULL,
                                     &temp_time, 10, 0, current.length,
                                     LST_SET_MSEC|LST_SET_SEC|LST_SET_MIN) == 1)
                        return PLUGIN_USB_CONNECTED;
                    set_time_start(chord_line, temp_time);
                    rb->gui_synclist_draw(&gui_editor);
                }
                break;
            case ACTION_TREE_STOP:
            case ACTION_STD_CANCEL:
                exit = true;
                break;
            default:
                if (rb->default_event_handler(button) == SYS_USB_CONNECTED)
                    return PLUGIN_USB_CONNECTED;
                break;
        }
    }

    FOR_NB_SCREENS(idx)
        rb->screens[idx]->scroll_stop();

    if (current.changed_chord)
    {
        MENUITEM_STRINGLIST(save_menu, "Save Changes?", NULL,
                            "Yes", "No (save later)", "Discard All Changes")
        button = 0;
        exit = false;
        while (!exit)
        {
            switch (rb->do_menu(&save_menu, &button, NULL, false))
            {
                case 0:
                    sort_chords();
                    save_changes();
                    exit = true;
                    break;
                case 1:
                    sort_chords();
                    exit = true;
                    break;
                case 2:
                    init_time_tag();
                    exit = true;
                    break;
                case MENU_ATTACHED_USB:
                    return PLUGIN_USB_CONNECTED;
            }
        }
    }
    return CHORD_GOTO_MAIN;
}

/*******************************
 * Settings.
 *******************************/
static void load_or_save_settings(bool save)
{
    static const char config_file[] = "chordplayer.cfg";
    static struct configdata config[] = {
#ifdef HAVE_LCD_COLOR
        { TYPE_INT, 0, 0xffffff, { .int_p = &prefs.inactive_color },
            "inactive color", NULL },
#endif
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.wrap }, "wrap", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.wipe }, "wipe", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.active_one_line },
            "active one line", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.autoscroll }, "autoscroll", NULL },
        { TYPE_INT,  0, 2, { .int_p =  &prefs.align }, "align", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.statusbar_on },
            "statusbar on", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.display_title },
            "display title", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.display_time },
            "display time", NULL },
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.backlight_on },
            "backlight on", NULL },

        { TYPE_STRING, 0, sizeof(prefs.chord_directory),
            { .string = prefs.chord_directory }, "chord directory", NULL },
        { TYPE_INT,  -1, NUM_CODEPAGES-1, { .int_p = &prefs.encoding },
            "encoding", NULL },
#ifdef CHORD_SUPPORT_ID3
        { TYPE_BOOL, 0, 1, { .bool_p = &prefs.read_id3 }, "read id3", NULL },
#endif
    };

    if (!save)
    {
        /* initialize setting */
#if LCD_DEPTH > 1
        prefs.active_color = rb->lcd_get_foreground();
        prefs.inactive_color = LCD_LIGHTGRAY;
#endif
        prefs.wrap = true;
        prefs.wipe = true;
        prefs.active_one_line = false;
        prefs.autoscroll = true;
        prefs.align = 1; /* center */
        prefs.statusbar_on = false;
        prefs.display_title = true;
        prefs.display_time = true;
        prefs.backlight_on = false;
#ifdef CHORD_SUPPORT_ID3
        prefs.read_id3 = true;
#endif
        rb->strcpy(prefs.chord_directory, "/Chords");
        prefs.encoding = -1; /* default codepage */

        configfile_load(config_file, config, ARRAYLEN(config), 0);
    }
    else if (rb->memcmp(&old_prefs, &prefs, sizeof(prefs)))
    {
        rb->splash(0, "Saving Settings");
        configfile_save(config_file, config, ARRAYLEN(config), 0);
    }
    rb->memcpy(&old_prefs, &prefs, sizeof(prefs));
}

static bool chord_theme_menu(void)
{
    enum {
        CHORD_MENU_STATUSBAR,
        CHORD_MENU_DISP_TITLE,
        CHORD_MENU_DISP_TIME,
#ifdef HAVE_LCD_COLOR
        CHORD_MENU_INACTIVE_COLOR,
#endif
        CHORD_MENU_BACKLIGHT,
    };

    int selected = 0;
    bool exit = false, usb = false;

    MENUITEM_STRINGLIST(menu, "Theme Settings", NULL,
                        "Show Statusbar", "Display Title",
                        "Display Time",
#ifdef HAVE_LCD_COLOR
                        "Inactive Colour",
#endif
                        "Backlight Always On");

    while (!exit && !usb)
    {
        switch (rb->do_menu(&menu, &selected, NULL, false))
        {
            case CHORD_MENU_STATUSBAR:
                usb = rb->set_bool("Show Statusbar", &prefs.statusbar_on);
                break;
            case CHORD_MENU_DISP_TITLE:
                usb = rb->set_bool("Display Title", &prefs.display_title);
                break;
            case CHORD_MENU_DISP_TIME:
                usb = rb->set_bool("Display Time", &prefs.display_time);
                break;
#ifdef HAVE_LCD_COLOR
            case CHORD_MENU_INACTIVE_COLOR:
                usb = rb->set_color(NULL, "Inactive Colour",
                                    &prefs.inactive_color, -1);
                break;
#endif
            case CHORD_MENU_BACKLIGHT:
                usb = rb->set_bool("Backlight Always On", &prefs.backlight_on);
                break;
            case MENU_ATTACHED_USB:
                usb = true;
                break;
            default:
                exit = true;
                break;
        }
    }

    return usb;
}

static bool chord_display_menu(void)
{
    enum {
        CHORD_MENU_WRAP,
        CHORD_MENU_WIPE,
        CHORD_MENU_ALIGN,
        CHORD_MENU_LINE_MODE,
        CHORD_MENU_SCROLL_MODE,
    };

    int selected = 0;
    bool exit = false, usb = false;

    MENUITEM_STRINGLIST(menu, "Display Settings", NULL,
                        "Wrap", "Wipe", "Alignment",
                        "Activate Only Current Line",
                        "Automatic Scrolling");

    struct opt_items align_names[] = {
        {"Left", -1}, {"Centre", -1}, {"Right", -1},
    };

    while (!exit && !usb)
    {
        switch (rb->do_menu(&menu, &selected, NULL, false))
        {
            case CHORD_MENU_WRAP:
                usb = rb->set_bool("Wrap", &prefs.wrap);
                break;
            case CHORD_MENU_WIPE:
                usb = rb->set_bool("Wipe", &prefs.wipe);
                break;
            case CHORD_MENU_ALIGN:
                usb = rb->set_option("Alignment", &prefs.align, RB_INT,
                                     align_names, 3, NULL);
                break;
            case CHORD_MENU_LINE_MODE:
                usb = rb->set_bool("Activate Only Current Line",
                                        &prefs.active_one_line);
                break;
            case CHORD_MENU_SCROLL_MODE:
                usb = rb->set_bool("Automatic Scrolling", &prefs.autoscroll);
                break;
            case MENU_ATTACHED_USB:
                usb = true;
                break;
            default:
                exit = true;
                break;
        }
    }

    return usb;
}

static bool chord_lyrics_menu(void)
{
    enum {
        _MENU_ENCODING,
#ifdef CHORD_SUPPORT_ID3
        CHORD_MENU_READ_ID3,
#endif
        CHORD_MENU_CHORD_DIR,
    };

    int selected = 0;
    bool exit = false, usb = false;

    struct opt_items cp_names[NUM_CODEPAGES+1];
    int old_val;

    MENUITEM_STRINGLIST(menu, "Chords Settings", NULL,
                        "Encoding",
#ifdef CHORD_SUPPORT_ID3
                        "Read ID3 tag",
#endif
                        "Chord Directry");

    cp_names[0].string = "Use default codepage";
    cp_names[0].voice_id = -1;
    for (old_val = 1; old_val < NUM_CODEPAGES+1; old_val++)
    {
        cp_names[old_val].string = rb->get_codepage_name(old_val-1);
        cp_names[old_val].voice_id = -1;
    }

    while (!exit && !usb)
    {
        switch (rb->do_menu(&menu, &selected, NULL, false))
        {
            case _MENU_ENCODING:
                prefs.encoding++;
                old_val = prefs.encoding;
                usb = rb->set_option("Encoding", &prefs.encoding, RB_INT,
                                     cp_names, NUM_CODEPAGES+1, NULL);
                if (prefs.encoding != old_val)
                {
                    save_changes();
                    if (current.type < NUM_TYPES)
                    {
                        /* let reload chord file to apply encoding setting */
                        reset_current_data();
                    }
                }
                prefs.encoding--;
                break;
#ifdef CHORD_SUPPORT_ID3
            case CHORD_MENU_READ_ID3:
                usb = rb->set_bool("Read ID3 tag", &prefs.read_id3);
                break;
#endif
            case CHORD_MENU_CHORD_DIR:
                rb->strcpy(temp_buf, prefs.chord_directory);
                if (!rb->kbd_input(temp_buf, sizeof(prefs.chord_directory), NULL))
                    rb->strcpy(prefs.chord_directory, temp_buf);
                break;
            case MENU_ATTACHED_USB:
                usb = true;
                break;
            default:
                exit = true;
                break;
        }
    }

    return usb;
}

#ifdef CHORD_DEBUG
static const char* chord_debug_data(int selected, void * data,
                                  char * buffer, size_t buffer_len)
{
    (void)data;
    switch (selected)
    {
        case 0:
            rb->strlcpy(buffer, current.mp3_file, buffer_len);
            break;
        case 1:
            rb->strlcpy(buffer, current.chord_file, buffer_len);
            break;
        case 2:
            rb->snprintf(buffer, buffer_len, "buf usage: %d,%d/%d",
                            (int)chord_buffer_used, (int)chord_buffer_end,
                            (int)chord_buffer_size);
            break;
        case 3:
            rb->snprintf(buffer, buffer_len, "line count: %d,%d",
                            current.n_chord_line, current.n_chord_brpos);
            break;
        case 4:
            rb->snprintf(buffer, buffer_len, "loaded chord? %s",
                            current.loaded_chord?"yes":"no");
            break;
        case 5:
            rb->snprintf(buffer, buffer_len, "too many lines? %s",
                            current.too_many_lines?"yes":"no");
            break;
        default:
            return NULL;
    }
    return buffer;
}

static bool chord_debug_menu(void)
{
    struct simplelist_info info;
    rb->simplelist_info_init(&info, "Debug", 6, NULL);
    info.scroll_all = true;
    info.get_name = chord_debug_data;
    return rb->simplelist_show_list(&info);
}
#endif

/* returns one of enum chord_screen or enum plugin_status */
static int chord_menu(void)
{
    enum {
        CHORD_MENU_THEME,
        CHORD_MENU_DISPLAY,
        CHORD_MENU_LYRICS,
        CHORD_MENU_PLAYBACK,
#ifdef CHORD_DEBUG
        CHORD_MENU_DEBUG,
#endif
        CHORD_MENU_OFFSET,
        CHORD_MENU_TIMETAG_EDITOR,
        CHORD_MENU_QUIT,
    };

    MENUITEM_STRINGLIST(menu, "Chordplayer", NULL,
                        "Theme Settings",
                        "Display Settings",
                        "Chord Settings",
                        "Playback Control",
#ifdef CHORD_DEBUG
                        "Debug",
#endif
                        "Time Offset", "Timetag Editor",
                        "Quit");
    int selected = 0, ret = CHORD_GOTO_MENU;
    bool usb = false;

    while (ret == CHORD_GOTO_MENU)
    {
        switch (rb->do_menu(&menu, &selected, NULL, false))
        {
            case CHORD_MENU_THEME:
                usb = chord_theme_menu();
                break;
            case CHORD_MENU_DISPLAY:
                usb = chord_display_menu();
                break;
            case CHORD_MENU_LYRICS:
                usb = chord_lyrics_menu();
                break;
            case CHORD_MENU_PLAYBACK:
                usb = playback_control(NULL);
                ret = CHORD_GOTO_MAIN;
                break;
#ifdef CHORD_DEBUG
            case CHORD_MENU_DEBUG:
                usb = chord_debug_menu();
                ret = CHORD_GOTO_MAIN;
                break;
#endif
            case CHORD_MENU_OFFSET:
                usb = (chord_set_time("Time Offset", "sec", &current.offset,
                                    10, -60*1000, 60*1000,
                                    LST_SET_MSEC|LST_SET_SEC) == 1);
                ret = CHORD_GOTO_MAIN;
                break;
            case CHORD_MENU_TIMETAG_EDITOR:
                ret = CHORD_GOTO_EDITOR;
                break;
            case CHORD_MENU_QUIT:
                ret = PLUGIN_OK;
                break;
            case MENU_ATTACHED_USB:
                usb = true;
                break;
            default:
                ret = CHORD_GOTO_MAIN;
                break;
        }
        if (usb)
            ret = PLUGIN_USB_CONNECTED;
    }
    return ret;
}

/*******************************
 * Main. 
 *******************************/
/* returns true if song has changed to know when to load new chords. */
static bool check_audio_status(void)
{
    static int last_audio_status = 0;
    if (current.ff_rewind == -1)
        current.audio_status = rb->audio_status();
    current.id3 = rb->audio_current_track();
    if ((last_audio_status^current.audio_status)&AUDIO_STATUS_PLAY)
    {
        last_audio_status = current.audio_status;
        return true;
    }
    if (AUDIO_STOP || current.id3 == NULL)
        return false;
    if (rb->strcmp(current.mp3_file, current.id3->path))
    {
        return true;
    }
    return false;
}
static void ff_rewind(long time)
{
    rb->audio_ff_rewind(time);
    rb->sleep(HZ/10); /* take effect seeking */
}

static int handle_button(void)
{
    int ret = CHORD_GOTO_MAIN;
    static int step = 0;
    int limit, button = rb->get_action(CONTEXT_WPS, HZ/10);
    switch (button)
    {
        case ACTION_WPS_BROWSE:
        case ACTION_WPS_STOP:
            save_changes();
            ret = PLUGIN_OK;
            break;
        case ACTION_WPS_PLAY:
            if (AUDIO_STOP && rb->global_status->resume_index != -1)
            {
                if (rb->playlist_resume() != -1)
                {
                    rb->playlist_resume_track(rb->global_status->resume_index,
                        rb->global_status->resume_crc32,
                        rb->global_status->resume_elapsed,
                        rb->global_status->resume_offset);
                }
            }
            else if (AUDIO_PAUSE)
                rb->audio_resume();
            else
                rb->audio_pause();
            break;
        case ACTION_WPS_SEEKFWD:
        case ACTION_WPS_SEEKBACK:
            if (AUDIO_STOP)
                break;
            if (current.ff_rewind > -1)
            {
                if (button == ACTION_WPS_SEEKFWD)
                    /* fast forwarding, calc max step relative to end */
                    limit = (current.length - current.ff_rewind) * 3 / 100;
                else
                    /* rewinding, calc max step relative to start */
                    limit = (current.ff_rewind) * 3 / 100;
                limit = MAX(limit, 500);

                if (step > limit)
                    step = limit;

                if (button == ACTION_WPS_SEEKFWD)
                    current.ff_rewind += step;
                else
                    current.ff_rewind -= step;

                if (current.ff_rewind > current.length-100)
                    current.ff_rewind = current.length-100;
                if (current.ff_rewind < 0)
                    current.ff_rewind = 0;

                /* smooth seeking by multiplying step by: 1 + (2 ^ -accel) */
                step += step >> (rb->global_settings->ff_rewind_accel + 3);
            }
            else
            {
                current.ff_rewind = current.elapsed;
                rb->audio_pre_ff_rewind();
                step = 1000 * rb->global_settings->ff_rewind_min_step;
            }
            break;
        case ACTION_WPS_STOPSEEK:
            if (current.ff_rewind == -1)
                break;
            ff_rewind(current.ff_rewind);
            current.elapsed = current.ff_rewind;
            current.ff_rewind = -1;
            break;
        case ACTION_WPS_SKIPNEXT:
            rb->audio_next();
            break;
        case ACTION_WPS_SKIPPREV:
            if (current.elapsed < 3000)
            {
                rb->audio_prev();
            }
            else
            {
                rb->audio_pre_ff_rewind();
                ff_rewind(0);
            }
            break;
        case ACTION_WPS_VOLDOWN:
            if (!prefs.autoscroll)
            {
                current.scroll -= 3000;
                if (current.scroll < 0)
                    current.scroll = 0;
            }
            else
            {
                rb->adjust_volume(-1);
            }
            break;
        case ACTION_WPS_VOLUP:
            if (!prefs.autoscroll)
            {
                current.scroll += 3000;
                if (current.scroll > current.length)
                    current.scroll = current.length;
            }
            else
            {
                rb->adjust_volume(1);
            }
            break;
        case ACTION_WPS_CONTEXT:
            ret = CHORD_GOTO_EDITOR;
            break;
        case ACTION_WPS_MENU:
            ret = CHORD_GOTO_MENU;
            break;
        default:
            if(rb->default_event_handler(button) == SYS_USB_CONNECTED)
                ret = PLUGIN_USB_CONNECTED;
            break;
    }
    return ret;
}

static int chord_main(void)
{
    int ret = CHORD_GOTO_MAIN;
    long id3_timeout = 0;
    bool update_display_state = true;

    /* y offset of vp_chords */
    int h = (prefs.display_title?font_ui_height:0)+
            (prefs.display_time?SYSFONT_HEIGHT*2:0);


    FOR_NB_SCREENS(i)
    {
        rb->viewportmanager_theme_enable(i, prefs.statusbar_on, &vp_info[i]);
        vp_info[i].font = uifont;
        vp_chords[i] = vp_info[i];
        vp_chords[i].flags &= ~VP_FLAG_ALIGNMENT_MASK;
        vp_chords[i].y += h;
        vp_chords[i].height -= h;
    }

#ifdef HAVE_BACKLIGHT
    if (prefs.backlight_on)
        backlight_ignore_timeout();
#endif

    /* in case settings that may affect break position
     * are changed (statusbar_on and wrap). */
    if (!current.too_many_lines)
        calc_brpos(NULL, 0);

    while (ret == CHORD_GOTO_MAIN)
    {
        if (check_audio_status())
        {
            update_display_state = true;
            if (AUDIO_STOP)
            {
                current.id3 = NULL;
                id3_timeout = 0;
            }
            else if (rb->strcmp(current.mp3_file, current.id3->path))
            {
                save_changes();
                reset_current_data();
                rb->strcpy(current.mp3_file, current.id3->path);
                id3_timeout = *rb->current_tick+HZ*3;
                current.found_chord = false;
            }
        }
        if (current.id3 && current.id3->length)
        {
            if (current.ff_rewind == -1)
            {
                long di = current.id3->elapsed - current.elapsed;
                if (di < -250 || di > 0)
                    current.elapsed = current.id3->elapsed;
            }
            else
                current.elapsed = current.ff_rewind;
            current.length = current.id3->length;
            if (current.elapsed > current.length)
                current.elapsed = current.length;
        }
        else
        {
            current.elapsed = 0;
            current.length =  1;
            current.scroll =  0;
        }

        if (current.id3 && id3_timeout &&
            (TIME_AFTER(*rb->current_tick, id3_timeout) ||
                current.id3->artist))
        {
            update_display_state = true;
            id3_timeout = 0;

            current.found_chord = find_chord_file();
#ifdef CHORD_SUPPORT_ID3
            if (!current.found_chord && prefs.read_id3)
            {
                /* no chord file found. try to read from id3 tag. */
                current.found_chord = read_id3();
            }
#endif
        }
        else if (current.found_chord && !current.loaded_chord)
        {
            /* current.loaded_chord is false after changing encode setting */
            update_display_state = true;
            display_state();
            load_chord_file();
        }
        if (update_display_state)
        {
            if (current.type == ID3_USLT)
                current.wipe = false;
            else
                current.wipe = prefs.wipe;
            display_state();
            update_display_state = false;
        }
        if (AUDIO_PLAY)
        {
            if (prefs.display_time)
                display_time();
            if (!id3_timeout)
                display_chords();
        }

        ret = handle_button();
    }

    FOR_NB_SCREENS(i)
        rb->viewportmanager_theme_undo(i, false);

#ifdef HAVE_BACKLIGHT
    if (prefs.backlight_on)
        backlight_use_settings();
#endif

    return ret;
}

/* this is the plugin entry point */
enum plugin_status plugin_start(const void* parameter)
{
    int ret = CHORD_GOTO_MAIN;

    /* initialize settings. */
    load_or_save_settings(false);

    uifont = rb->screens[0]->getuifont();
    font_ui_height = rb->font_get(uifont)->height;

    chord_buffer = rb->plugin_get_buffer(&chord_buffer_size);
    chord_buffer = ALIGN_UP(chord_buffer, 4); /* 4 bytes aligned */
    chord_buffer_size = (chord_buffer_size - 4)&~3;

    reset_current_data();
    current.id3 = NULL;
    current.mp3_file[0] = 0;
    current.chord_file[0] = 0;
    current.ff_rewind = -1;
    current.found_chord = false;
    current.scroll = 0;
    if (parameter && check_audio_status())
    {
        const char *ext;
        rb->strcpy(current.mp3_file, current.id3->path);
        /* use passed parameter as chord file. */
        rb->strcpy(current.chord_file, parameter);
        if (!rb->file_exists(current.chord_file))
        {
            rb->splash(HZ, "Specified file does not exist.");
            return PLUGIN_ERROR;
        }
        ext = rb->strrchr(current.chord_file, '.');
        if (!ext) ext = current.chord_file;
        for (current.type = 0; current.type < NUM_TYPES; current.type++)
        {
            if (!rb->strcasecmp(ext, extentions[current.type]))
                break;
        }
        if (current.type == NUM_TYPES)
        {
            rb->splashf(HZ, "%s is not supported", ext);
            return PLUGIN_ERROR;
        }
        current.found_chord = true;
    }

    while (ret >= PLUGIN_OTHER)
    {
        switch (ret)
        {
            case CHORD_GOTO_MAIN:
                ret = chord_main();
                break;
            case CHORD_GOTO_MENU:
                ret = chord_menu();
                break;
            case CHORD_GOTO_EDITOR:
                ret = timetag_editor();
                break;
            default:
                ret = PLUGIN_ERROR;
                break;
        }
    }

    load_or_save_settings(true);
    return ret;
}
